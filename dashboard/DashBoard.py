import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st


from chatbot import render_chatbot
import plotly.graph_objects as go

ZONA_HORARIA = "America/Mexico_City"  # los timestamps de la base vienen en UTC
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

st.set_page_config(page_title="Dashboard IoT - Tinaco", layout="wide")

UMBRAL_FLUJO = 22.0
RUTA_DB = "dashboard/iot.db"


# funcion convertor de psi (en base a foto de miguel)
def raw_to_psi(raw_val):
    raw = [353, 1110, 1468, 1647, 1872, 2090]
    psi = [14.7, 20.0, 25.0, 30.0, 35.0, 40.0]

    if pd.isna(raw_val):
        return None
    if raw_val <= raw[0]:
        return psi[0]
    if raw_val >= raw[-1]:
        return psi[-1]

    for i in range(len(raw) - 1):
        if raw[i] <= raw_val <= raw[i + 1]:
            slope = (psi[i + 1] - psi[i]) / (raw[i + 1] - raw[i])
            return psi[i] + slope * (raw_val - raw[i])
    return 0


# funcion para los datos de la base
def load_data(db_path):
    conn = sqlite3.connect(db_path)
    query = """
        SELECT
            d.client_id,
            d.timestamp,
            d.distance,
            d.pressure,
            c.radius,
            c.max_height
        FROM data_entries d
        JOIN client c ON d.client_id = c.id
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    df["datetime"] = pd.to_datetime(df["timestamp"], unit="s")

    # Cálculos de nivel
    df["water_level"] = df["max_height"] - (df["distance"] / 100)
    # Cálculo del porcentaje: (Nivel actual / Altura máxima) * 100
    df["water_level_pct"] = (df["water_level"] / df["max_height"]) * 100

    # limitar valores para que el porcentaje no baje de 0 ni suba de 100
    df["water_level_pct"] = df["water_level_pct"].clip(lower=0, upper=100)

    df["pressure_psi"] = df["pressure"].apply(raw_to_psi)

    # Según chat la presión necesaria = altura del tinaco * 1.5

    return df


def cargar_datos():
    """Devuelve (df, error). Se llama en cada refresco para leer datos nuevos."""
    try:
        return load_data(RUTA_DB), None
    except Exception as e:
        return None, str(e)


def datos_cliente(df, cliente):
    return df[df["client_id"] == cliente].sort_values("datetime")


# icono svg del tinaco: el agua azul sube según el porcentaje de llenado
def svg_tinaco(nivel_pct):
    sin_datos = nivel_pct is None or pd.isna(nivel_pct)
    p = 0.0 if sin_datos else max(0.0, min(100.0, float(nivel_pct))) / 100

    # zona interior del tinaco (donde se dibuja el agua)
    y_arriba, y_abajo = 22, 178
    alto_agua = (y_abajo - y_arriba) * p
    y_agua = y_abajo - alto_agua

    # el azul se hace más intenso conforme se llena
    claro = (147, 197, 253)  # azul claro
    fuerte = (29, 78, 216)  # azul intenso
    r, g, b = (round(c1 + (c2 - c1) * p) for c1, c2 in zip(claro, fuerte))
    color_agua = f"rgb({r},{g},{b})"

    texto = "Sin datos" if sin_datos else f"{p * 100:.0f}%"
    tam_texto = 16 if sin_datos else 26

    cuerpo = (
        "M34 34 Q34 24 46 22 L104 22 Q116 24 116 34 "
        "L120 166 Q120 178 106 178 L44 178 Q30 178 30 166 Z"
    )

    svg = f"""
<svg viewBox="0 0 150 200" width="100%" style="max-width:150px;display:block;margin:auto"
     xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Nivel del tinaco: {texto}">
<defs><clipPath id="interior-tinaco"><path d="{cuerpo}"/></clipPath></defs>
<path d="{cuerpo}" fill="#e5e7eb"/>
<g clip-path="url(#interior-tinaco)">
<rect x="0" y="{y_agua:.1f}" width="150" height="{alto_agua + 2:.1f}" fill="{color_agua}"/>
<rect x="0" y="{y_agua:.1f}" width="150" height="3" fill="#ffffff" opacity="0.35"/>
</g>
<g stroke="#374151" stroke-width="2" opacity="0.35">
<line x1="33" y1="70" x2="117" y2="70"/>
<line x1="32" y1="110" x2="118" y2="110"/>
<line x1="31" y1="148" x2="119" y2="148"/>
</g>
<path d="{cuerpo}" fill="none" stroke="#374151" stroke-width="4"/>
<rect x="52" y="8" width="46" height="14" rx="4" fill="#4b5563" stroke="#374151" stroke-width="3"/>
<rect x="40" y="176" width="70" height="10" rx="3" fill="#4b5563"/>
<text x="75" y="112" text-anchor="middle" font-family="sans-serif" font-weight="700"
      font-size="{tam_texto}" fill="#111827" stroke="#ffffff" stroke-width="4"
      paint-order="stroke">{texto}</text>
</svg>
"""
    # sin líneas vacías ni sangría para que markdown no lo convierta en bloque de código
    return "".join(linea.strip() + " " for linea in svg.splitlines() if linea.strip())


def horas_suministro(df_cliente):
    hora_local = (
        df_cliente["datetime"].dt.tz_localize("UTC").dt.tz_convert(ZONA_HORARIA)
    )
    return pd.DataFrame(
        {
            "dia": hora_local.dt.dayofweek.values,
            "hora": hora_local.dt.hour.values,
            "con_agua": (df_cliente["pressure_psi"] >= UMBRAL_FLUJO).values,
        }
    )


def figura_mapa_calor(tabla):
    agrupado = tabla.groupby(["dia", "hora"])["con_agua"].agg(["mean", "size"])
    pct = agrupado["mean"].unstack().reindex(index=range(7), columns=range(24)) * 100
    lecturas = (
        agrupado["size"]
        .unstack()
        .reindex(index=range(7), columns=range(24))
        .fillna(0)
        .astype(int)
    )
    horas_x = [f"{h:02d}:00" for h in range(24)]
    fig = go.Figure()

    # capa gris: celdas sin lecturas (distinto de "0 % con agua")
    fig.add_trace(
        go.Heatmap(
            z=(lecturas.values == 0).astype(float),
            x=horas_x,
            y=DIAS,
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "#9ca3af"]],
            zmin=0,
            zmax=1,
            xgap=2,
            ygap=2,
            showscale=False,
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Heatmap(
            z=pct.values,
            x=horas_x,
            y=DIAS,
            customdata=lecturas.values,
            colorscale="Blues",
            zmin=0,
            zmax=100,
            xgap=2,
            ygap=2,
            colorbar=dict(title="% con agua", ticksuffix="%"),
            hovertemplate="%{y} %{x}<br>Con agua: %{z:.0f}%<br>Lecturas: %{customdata}<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)  # lunes arriba
    fig.update_xaxes(title="Hora del día", tickangle=0, dtick=2, showgrid=False)
    fig.update_layout(
        height=320, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig


def resumen_mejores_horas(tabla, cuantas=3):
    por_hora = tabla.groupby("hora")["con_agua"].mean() * 100
    por_hora = por_hora[por_hora > 0].sort_values(ascending=False).head(cuantas)
    if por_hora.empty:
        return "Todavía no se ha detectado suministro en el historial."
    horas = ", ".join(f"**{h:02d}:00** ({v:.0f} %)" for h, v in por_hora.items())
    return f"Horas en que más seguido llega el agua: {horas}"


# ---------------------------------------------------------------------------
# Página 1: Monitoreo
# ---------------------------------------------------------------------------
def pagina_monitoreo():
    st.title("💧 Dashboard IoT: Nivel y Presión de Agua")
    st.markdown(
        "Visualización en tiempo real del estado del tinaco y la presión de la red hidráulica."
    )

    # opciones de auto-refresco (solo aplican a esta página)
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔄 Actualización Automática")
    auto_refresh = st.sidebar.checkbox("Activar auto-refresco", value=True)
    refresh_time = st.sidebar.slider("Segundos entre actualizaciones", 1, 30, 5)

    # panel en vivo: solo este bloque se vuelve a ejecutar en cada refresco
    @st.fragment(run_every=refresh_time if auto_refresh else None)
    def panel_en_vivo(cliente):
        df, error = cargar_datos()
        if error:
            st.error(f"Error al conectar con la base de datos: {error}")
            return

        df_filtered = datos_cliente(df, cliente)

        # semaforo para ver si entra agua
        st.markdown(f"### Estado actual del sistema: `{cliente}`")
        col1, col2, col3, col4 = st.columns(4)

        if not df_filtered.empty:
            ultimo_dato = df_filtered.iloc[-1]
            presion_actual = ultimo_dato["pressure_psi"]

            if presion_actual >= UMBRAL_FLUJO:
                estado_suministro = "🟢 Entrando agua"
            else:
                estado_suministro = "🔴 Sin suministro"

            col1.metric(
                label="Nivel de Agua Actual",
                value=f"{ultimo_dato['water_level_pct']:.1f} %",
            )
            col2.metric(label="Presión de Entrada", value=f"{presion_actual:.1f} PSI")
            col3.metric(label="Estado de Red", value=estado_suministro)
            col4.metric(
                label="Última Lectura",
                value=ultimo_dato["datetime"].strftime("%H:%M:%S - %d/%m/%Y"),
            )
        else:
            st.warning("No hay registros para este cliente.")

        st.markdown("---")

        # graficas con plotly
        col_chart1, col_chart2 = st.columns(2)

        with col_chart1:
            st.markdown("#### Nivel de llenado del tinaco")
            col_icono, col_grafica = st.columns([1, 3], vertical_alignment="center")

            with col_icono:
                nivel_actual = (
                    None
                    if df_filtered.empty
                    else df_filtered["water_level_pct"].iloc[-1]
                )
                st.markdown(svg_tinaco(nivel_actual), unsafe_allow_html=True)

            with col_grafica:
                fig_level = px.line(
                    df_filtered,
                    x="datetime",
                    y="water_level_pct",
                    labels={"datetime": "Fecha", "water_level_pct": "Nivel (%)"},
                    markers=True,
                )
                fig_level.update_traces(line_color="#1f77b4")
                # Fijar el eje Y de 0 a 110 para dar espacio visual
                fig_level.update_yaxes(range=[0, 110])

                if not df_filtered.empty:
                    fig_level.add_hline(
                        y=100,
                        line_dash="dash",
                        line_color="red",
                        annotation_text="Capacidad Máxima (100%)",
                    )

                st.plotly_chart(fig_level, use_container_width=True)

        with col_chart2:
            st.markdown("#### Comportamiento de presión (Calle)")
            fig_pressure = px.line(
                df_filtered,
                x="datetime",
                y="pressure_psi",
                labels={"datetime": "Fecha", "pressure_psi": "Presión (PSI)"},
                markers=True,
            )
            fig_pressure.update_traces(line_color="#ff7f0e")
            fig_pressure.add_hline(
                y=UMBRAL_FLUJO,
                line_dash="dash",
                line_color="green",
                annotation_text="Umbral de flujo",
            )
            st.plotly_chart(fig_pressure, use_container_width=True)

        # opcion para ver base de datos
        st.markdown("### 📋 Registro Histórico")
        if st.checkbox("Mostrar tabla de mediciones", key="tabla_mediciones"):
            st.dataframe(
                df_filtered[
                    [
                        "datetime",
                        "distance",
                        "water_level",
                        "water_level_pct",
                        "pressure",
                        "pressure_psi",
                    ]
                ],
                use_container_width=True,
            )
        st.markdown("---")
        st.markdown("#### ¿A qué horas llega el agua?")
        if df_filtered.empty:
            st.info("Sin datos suficientes para el mapa de calor.")
        else:
            tabla_horas = horas_suministro(df_filtered)
            st.markdown(resumen_mejores_horas(tabla_horas))
            st.plotly_chart(figura_mapa_calor(tabla_horas), use_container_width=True)
            st.caption(
                "Porcentaje de lecturas con presión arriba del umbral de flujo, "
                "por día y hora (hora del centro de México). Celdas grises: sin lecturas."
            )

    panel_en_vivo(st.session_state.cliente)


# ---------------------------------------------------------------------------
# Página 2: Asistente IA
# ---------------------------------------------------------------------------
def pagina_asistente():
    cliente = st.session_state.cliente

    st.title("🤖 Asistente IA")
    st.markdown(
        "Pregunta sobre el nivel, la presión o el suministro del tinaco seleccionado."
    )

    # Los datos se leen de nuevo en cada pregunta (cada pregunta provoca un rerun)
    df, error = cargar_datos()
    if error:
        st.error(f"Error al conectar con la base de datos: {error}")
        return

    render_chatbot(datos_cliente(df, cliente), cliente, UMBRAL_FLUJO)


# ---------------------------------------------------------------------------
# Común a ambas páginas: selector de tinaco + navegación
# ---------------------------------------------------------------------------
df_inicial, error_inicial = cargar_datos()
if error_inicial:
    st.error(f"Error al conectar con la base de datos: {error_inicial}")
    st.stop()

st.sidebar.header("⚙️ Debug")
st.sidebar.selectbox(
    "Selecciona el Tinaco (Client ID)",
    df_inicial["client_id"].unique(),
    key="cliente",  # se comparte entre páginas vía st.session_state.cliente
)

pagina = st.navigation(
    [
        st.Page(pagina_monitoreo, title="Monitoreo", icon="💧", default=True),
        st.Page(pagina_asistente, title="Asistente IA", icon="🤖"),
    ]
)
pagina.run()
