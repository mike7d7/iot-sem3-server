import sqlite3

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from chatbot import render_chatbot

st.set_page_config(page_title="Dashboard IoT - Tinaco", page_icon="💧", layout="wide")

UMBRAL_FLUJO = 22.0
RUTA_DB = "dashboard/iot.db"
ZONA_HORARIA = "America/Mexico_City"  # los timestamps de la base vienen en UTC
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

# ---------------------------------------------------------------------------
# Paleta: estilo clásico (crema, blanco, azul marino)
# ---------------------------------------------------------------------------
FONDO = "#f6f4ef"  # fondo crema
TARJETA = "#ffffff"  # tarjetas
BORDE = "#d8d4ca"  # bordes finos
NAVY = "#1b2a41"  # azul marino: títulos y barra lateral
ACENTO = "#1f4e79"  # azul acero: nivel, etiquetas, barras
TEXTO = "#1f2933"  # texto principal
SUAVE = "#5f6b7a"  # texto secundario
PRESION = "#b8651b"  # línea de presión
OK = "#2f7d4f"  # hay suministro
ALERTA = "#a83232"  # sin suministro

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:wght@600;700&display=swap');

html, body, .stApp, button, input, textarea, select {
    font-family: 'Source Sans 3', 'Segoe UI', Arial, sans-serif; }
.stApp { background: $FONDO; color: $TEXTO; color-scheme: light; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.6rem; max-width: 1400px; }
hr { border-color: $BORDE !important; }

/* texto del área principal (fijo, para que no cambie con el modo oscuro del sistema) */
.block-container p, .block-container li, .block-container label,
.block-container [data-testid="stWidgetLabel"] p { color: $TEXTO; }
.block-container [data-testid="stCaptionContainer"] p { color: $SUAVE; }

/* barra lateral azul marino */
[data-testid="stSidebar"] { background: $NAVY; }
[data-testid="stSidebar"] * { color: #e6ebf2; }
[data-testid="stSidebar"] .etiqueta { color: #9dc3e6; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.18) !important; }
/* selector del tinaco: caja blanca con texto oscuro */
[data-testid="stSidebar"] .react-aria-ComboBox [role="group"] { background: #ffffff !important;
    border: 1px solid #ffffff !important; border-radius: 4px; }
[data-testid="stSidebar"] .react-aria-ComboBox input { color: $TEXTO !important;
    -webkit-text-fill-color: $TEXTO !important; }
[data-testid="stSidebar"] .react-aria-ComboBox button,
[data-testid="stSidebar"] .react-aria-ComboBox svg { color: $TEXTO !important; }

/* casillas y deslizador: azul en vez del rojo por defecto de Streamlit */
[data-testid="stCheckbox"] label > span + div {
    background: #ffffff !important; background-color: #ffffff !important;
    border: 1.5px solid $NAVY !important; border-radius: 3px; }
[data-testid="stCheckbox"] label[data-selected="true"] > span + div {
    background: $ACENTO !important; background-color: $ACENTO !important;
    border-color: $ACENTO !important; }
[data-testid="stSidebar"] [data-testid="stCheckbox"] label[data-selected="true"] > span + div {
    background: #9dc3e6 !important; background-color: #9dc3e6 !important;
    border-color: #9dc3e6 !important; }
[data-testid="stSidebar"] [data-testid="stCheckbox"] label[data-selected="true"] svg polyline {
    stroke: $NAVY !important; }
[data-testid="stSlider"] div[data-orientation="horizontal"][style*="relative"] > div:first-child {
    background: rgba(255,255,255,.3) !important; }
[data-testid="stSlider"] div[data-orientation="horizontal"][style*="relative"] > div[data-rac] {
    background-color: #9dc3e6 !important; }
[data-testid="stSidebarNav"] a { border-radius: 4px; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: rgba(255,255,255,.12); }

/* encabezado de página */
.eyebrow { text-transform: uppercase; letter-spacing: .14em; font-size: .78rem;
           font-weight: 600; color: $SUAVE; }
.titulo { font-family: 'Source Serif 4', Georgia, serif; font-size: clamp(2rem, 3.6vw, 2.8rem);
          font-weight: 700; letter-spacing: -0.01em; line-height: 1.1; color: $NAVY;
          margin: .4rem 0 .7rem; padding-bottom: .7rem; border-bottom: 2px solid $NAVY; }
.subtitulo { color: $SUAVE; font-size: 1.05rem; margin-bottom: 1.6rem; }
.etiqueta { text-transform: uppercase; letter-spacing: .1em; font-size: .76rem;
            font-weight: 700; color: $ACENTO; margin: .1rem 0 .7rem; }

/* tarjetas de indicadores */
.kpi { background: $TARJETA; border: 1px solid $BORDE; border-top: 3px solid $NAVY;
       border-radius: 4px; padding: 1rem 1.3rem 1.2rem; min-height: 150px;
       box-shadow: 0 1px 3px rgba(27,42,65,.08); }
.kpi .etiqueta { margin-bottom: .45rem; color: $SUAVE; }
.kpi .valor { font-family: 'Source Serif 4', Georgia, serif; font-size: 2.5rem; font-weight: 700;
              line-height: 1.15; color: $NAVY; }
.kpi .valor.texto { font-size: 1.6rem; padding-top: .55rem; }
.kpi .unidad { font-family: 'Source Sans 3', sans-serif; font-size: 1rem; font-weight: 500;
               color: $SUAVE; margin-left: .4rem; }
.kpi .nota { color: $SUAVE; font-size: .9rem; margin-top: .55rem; }
.kpi .barra { height: 8px; border-radius: 2px; background: #e4e8ee; margin-top: .9rem;
              overflow: hidden; }
.kpi .barra > div { height: 100%; background: $ACENTO; }
.punto { display: inline-block; width: 12px; height: 12px; border-radius: 50%;
         margin-right: .6rem; vertical-align: baseline; }

/* contenedores con borde = tarjetas */
[class*="st-key-tarjeta"] { background: $TARJETA; border: 1px solid $BORDE !important;
    border-radius: 4px; padding: .4rem .6rem; box-shadow: 0 1px 3px rgba(27,42,65,.08); }

/* avisos */
[data-testid="stAlert"] { border-radius: 4px; }

/* botones (sugerencias del chat y limpiar) */
.block-container .stButton > button { background: $TARJETA; color: $NAVY;
    border: 1px solid $NAVY; border-radius: 4px; font-weight: 600; }
.block-container .stButton > button:hover { background: $NAVY; color: #ffffff; }
.block-container .stButton > button:hover p { color: #ffffff; }
.stButton > button p { white-space: normal; overflow: visible; text-overflow: clip; }
code { color: $NAVY !important; background: rgba(31,78,121,.10) !important; }

/* chat */
[data-testid="stChatMessage"] { background: $TARJETA; border: 1px solid $BORDE;
                                border-radius: 4px; padding: 1rem 1.2rem; }
[data-testid="stChatInput"] { background: $TARJETA; border: 1px solid $BORDE; border-radius: 4px; }
[data-testid="stChatInput"] textarea { color: $TEXTO; }
[data-testid="stBottom"] > div { background: $FONDO; }

/* chat y botones: colores fijos para que no dependan del modo claro/oscuro del sistema */
.block-container [data-testid^="stBaseButton"] { background: $TARJETA !important;
    border: 1px solid $NAVY !important; border-radius: 4px; }
.block-container [data-testid^="stBaseButton"] * { color: $NAVY !important; }
.block-container [data-testid^="stBaseButton"]:hover { background: $NAVY !important; }
.block-container [data-testid^="stBaseButton"]:hover * { color: #ffffff !important; }

[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"],
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] * { color: $TEXTO !important; }
[data-testid="stChatMessage"] code { color: $NAVY !important; }

[data-testid="stChatInput"], [data-testid="stChatInput"] > div,
[data-testid="stChatInput"] textarea { background: $TARJETA !important; color: $TEXTO !important; }
[data-testid="stChatInput"] { border: 1px solid $BORDE !important; box-shadow: 0 1px 3px rgba(27,42,65,.08); }
[data-testid="stChatInput"] textarea::placeholder { color: $SUAVE !important; opacity: 1; }
[data-testid="stChatInput"] button { background: $NAVY !important; border-radius: 4px; }
[data-testid="stChatInput"] button svg { color: #ffffff !important; fill: #ffffff !important; }

/* tabla */
[data-testid="stDataFrame"] { border: 1px solid $BORDE; border-radius: 4px; overflow: hidden; }
</style>
"""

for _nombre, _valor in dict(
    FONDO=FONDO,
    TARJETA=TARJETA,
    BORDE=BORDE,
    NAVY=NAVY,
    ACENTO=ACENTO,
    TEXTO=TEXTO,
    SUAVE=SUAVE,
).items():
    CSS = CSS.replace(f"${_nombre}", _valor)
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Piezas de interfaz reutilizables
# ---------------------------------------------------------------------------
def encabezado(seccion, titulo, subtitulo):
    st.markdown(
        f'<div class="eyebrow">{seccion} · TINACO INTELIGENTE</div>'
        f'<div class="titulo">{titulo}</div>'
        f'<div class="subtitulo">{subtitulo}</div>',
        unsafe_allow_html=True,
    )


def etiqueta(texto):
    st.markdown(f'<div class="etiqueta">{texto}</div>', unsafe_allow_html=True)


def tarjeta_kpi(titulo, valor, unidad="", nota="", barra_pct=None, texto=False):
    barra = ""
    if barra_pct is not None:
        barra = f'<div class="barra"><div style="width:{barra_pct:.0f}%"></div></div>'
    nota_html = f'<div class="nota">{nota}</div>' if nota else ""
    clase = "valor texto" if texto else "valor"
    unidad_html = f'<span class="unidad">{unidad}</span>' if unidad else ""
    return (
        f'<div class="kpi"><div class="etiqueta">{titulo}</div>'
        f'<div class="{clase}">{valor}{unidad_html}</div>{nota_html}{barra}</div>'
        f'<div style="height:12px"></div>'
    )


def estilo_figura(fig, alto=340):
    """Aplica el estilo clásico a una figura de plotly."""
    fig.update_layout(
        height=alto,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Source Sans 3, Arial, sans-serif", color=SUAVE, size=13),
        hoverlabel=dict(bgcolor=TARJETA, bordercolor=BORDE, font_color=TEXTO),
        showlegend=False,
    )
    # sin título en los ejes (la etiqueta de la tarjeta ya dice qué se grafica);
    # automargin evita que se recorten los números de los ejes
    fig.update_xaxes(
        gridcolor="rgba(31,41,51,0.08)",
        zeroline=False,
        linecolor=BORDE,
        title_text=None,
        automargin=True,
    )
    fig.update_yaxes(
        gridcolor="rgba(31,41,51,0.08)",
        zeroline=False,
        linecolor=BORDE,
        title_text=None,
        automargin=True,
    )
    return fig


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

    # convierte datetimes de utc a ZONA_HORARIA
    df["datetime"] = (
        pd.to_datetime(df["timestamp"], unit="s", utc=True)
        .dt.tz_convert(ZONA_HORARIA)
        .dt.tz_localize(None)
    )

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


# mapa de calor: % de lecturas con suministro por día de la semana y hora (hora local)
def horas_suministro(df_cliente):
    hora_local = df_cliente["datetime"]

    return pd.DataFrame(
        {
            "dia": hora_local.dt.dayofweek.values,
            "hora": hora_local.dt.hour.values,
            "con_agua": (df_cliente["pressure_psi"] >= UMBRAL_FLUJO).values,
        }
    )


def figura_mapa_calor(tabla):
    agrupado = tabla.groupby(["dia", "hora"])["con_agua"].agg(["mean", "size"])
    # filas = horas (24), columnas = días (7)  -> transpuesto para pantallas verticales
    pct = (
        agrupado["mean"].unstack().reindex(index=range(7), columns=range(24)) * 100
    ).T
    lecturas = (
        agrupado["size"]
        .unstack()
        .reindex(index=range(7), columns=range(24))
        .fillna(0)
        .astype(int)
    ).T

    horas_y = [f"{h:02d}:00" for h in range(24)]
    fig = go.Figure()

    # capa gris para las celdas sin lecturas (distinto de "0 % con agua")
    fig.add_trace(
        go.Heatmap(
            z=(lecturas.values == 0).astype(float),
            x=DIAS,
            y=horas_y,
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "#b9b9b9"]],
            zmin=0,
            zmax=1,
            xgap=3,
            ygap=3,
            showscale=False,
            hoverinfo="skip",
        )
    )

    fig.add_trace(
        go.Heatmap(
            z=pct.values,
            x=DIAS,
            y=horas_y,
            customdata=lecturas.values,
            # de azul muy claro (sin agua) a azul marino (agua casi siempre)
            colorscale=[[0, "#eef2f7"], [0.5, "#6b9bc9"], [1, "#12304f"]],
            zmin=0,
            zmax=100,
            xgap=3,
            ygap=3,
            colorbar=dict(
                orientation="h",
                ticksuffix="%",
                thickness=10,
                len=0.9,
                x=0.5,
                xanchor="center",
                y=-0.04,
                yanchor="top",
                outlinewidth=0,
                tickfont=dict(color=SUAVE),
            ),
            hovertemplate=(
                "%{x} %{y}<br>Con agua: %{z:.0f}%<br>"
                "Lecturas: %{customdata}<extra></extra>"
            ),
        )
    )

    estilo_figura(fig, alto=640)
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10))

    # horas hacia abajo (00:00 arriba), una etiqueta cada 2 horas
    fig.update_yaxes(
        autorange="reversed",
        showgrid=False,
        linecolor="rgba(0,0,0,0)",
        tickmode="array",
        tickvals=horas_y[::2],
        ticktext=horas_y[::2],
        title_text=None,
    )
    # días arriba, para que se lean junto al inicio del mapa
    fig.update_xaxes(
        side="top",
        showgrid=False,
        linecolor="rgba(0,0,0,0)",
        tickangle=0,
        title_text=None,
    )
    return fig


def resumen_mejores_horas(tabla, cuantas=3):
    por_hora = tabla.groupby("hora")["con_agua"].mean() * 100
    por_hora = por_hora[por_hora > 0].sort_values(ascending=False).head(cuantas)
    if por_hora.empty:
        return "Todavía no se ha detectado suministro en el historial."
    horas = ", ".join(f"**{h:02d}:00** ({v:.0f} %)" for h, v in por_hora.items())
    return f"Horas en que más seguido llega el agua: {horas}"


# icono svg del tinaco: el agua azul sube según el porcentaje de llenado
def svg_tinaco(nivel_pct):
    sin_datos = nivel_pct is None or pd.isna(nivel_pct)
    p = 0.0 if sin_datos else max(0.0, min(100.0, float(nivel_pct))) / 100

    # zona interior del tinaco (donde se dibuja el agua)
    y_arriba, y_abajo = 22, 178
    alto_agua = (y_abajo - y_arriba) * p
    y_agua = y_abajo - alto_agua

    # el azul se hace más intenso conforme se llena: azul claro -> azul intenso
    claro = (166, 200, 235)
    fuerte = (20, 70, 140)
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
<path d="{cuerpo}" fill="#eef2f7"/>
<g clip-path="url(#interior-tinaco)">
<rect x="0" y="{y_agua:.1f}" width="150" height="{alto_agua + 2:.1f}" fill="{color_agua}"/>
<rect x="0" y="{y_agua:.1f}" width="150" height="3" fill="#ffffff" opacity="0.35"/>
</g>
<g stroke="#1b2a41" stroke-width="2" opacity="0.18">
<line x1="33" y1="70" x2="117" y2="70"/>
<line x1="32" y1="110" x2="118" y2="110"/>
<line x1="31" y1="148" x2="119" y2="148"/>
</g>
<path d="{cuerpo}" fill="none" stroke="#1b2a41" stroke-width="4"/>
<rect x="52" y="8" width="46" height="14" rx="4" fill="#44546a" stroke="#1b2a41" stroke-width="3"/>
<rect x="40" y="176" width="70" height="10" rx="3" fill="#44546a"/>
<text x="75" y="112" text-anchor="middle" font-family="Source Sans 3, Arial, sans-serif" font-weight="700"
      font-size="{tam_texto}" fill="#1b2a41" stroke="#ffffff" stroke-width="4"
      paint-order="stroke">{texto}</text>
</svg>
"""
    # sin líneas vacías ni sangría para que markdown no lo convierta en bloque de código
    return "".join(linea.strip() + " " for linea in svg.splitlines() if linea.strip())


# ---------------------------------------------------------------------------
# Página 1: Monitoreo
# ---------------------------------------------------------------------------
def pagina_monitoreo():
    encabezado(
        "MONITOREO",
        "Nivel y presión de agua",
        "Estado en tiempo real del tinaco y de la presión de la red hidráulica.",
    )

    # opciones de auto-refresco (solo aplican a esta página)
    st.sidebar.markdown("---")
    with st.sidebar:
        etiqueta("Actualización automática")
        auto_refresh = st.checkbox("Activar auto-refresco", value=True)
        refresh_time = st.slider("Segundos entre actualizaciones", 1, 30, 5)

    # panel en vivo: solo este bloque se vuelve a ejecutar en cada refresco
    @st.fragment(run_every=refresh_time if auto_refresh else None)
    def panel_en_vivo(cliente):
        df, error = cargar_datos()
        if error:
            st.error(f"Error al conectar con la base de datos: {error}")
            return

        df_filtered = datos_cliente(df, cliente)

        # semaforo para ver si entra agua
        etiqueta(f"Estado actual del sistema · {cliente}")
        col1, col2, col3, col4 = st.columns(4)

        if not df_filtered.empty:
            ultimo_dato = df_filtered.iloc[-1]
            presion_actual = ultimo_dato["pressure_psi"]
            nivel = ultimo_dato["water_level_pct"]

            if presion_actual >= UMBRAL_FLUJO:
                estado_html = (
                    f'<span class="punto" style="background:{OK}"></span>Entrando agua'
                )
                nota_estado = "La presión supera el umbral de flujo"
            else:
                estado_html = f'<span class="punto" style="background:{ALERTA}"></span>Sin suministro'
                nota_estado = "La presión está por debajo del umbral"

            col1.markdown(
                tarjeta_kpi("Nivel de agua", f"{nivel:.1f}", "%", barra_pct=nivel),
                unsafe_allow_html=True,
            )
            col2.markdown(
                tarjeta_kpi(
                    "Presión de entrada",
                    f"{presion_actual:.1f}",
                    "PSI",
                    nota=f"Umbral de flujo: {UMBRAL_FLUJO:g} PSI",
                ),
                unsafe_allow_html=True,
            )
            col3.markdown(
                tarjeta_kpi(
                    "Estado de la red", estado_html, nota=nota_estado, texto=True
                ),
                unsafe_allow_html=True,
            )
            col4.markdown(
                tarjeta_kpi(
                    "Última lectura",
                    ultimo_dato["datetime"].strftime("%H:%M:%S"),
                    nota=ultimo_dato["datetime"].strftime("%d/%m/%Y")
                    + " (hora de México)",
                    texto=True,
                ),
                unsafe_allow_html=True,
            )
        else:
            st.warning("No hay registros para este cliente.")

        st.write("")

        # graficas con plotly
        col_chart1, col_chart2 = st.columns(2)
        con_marcadores = len(df_filtered) <= 150  # con muchos puntos se vuelve ilegible

        with col_chart1:
            with st.container(border=True, key="tarjeta_nivel"):
                etiqueta("Nivel de llenado del tinaco")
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
                        markers=con_marcadores,
                    )
                    fig_level.update_traces(line_color=ACENTO, line_width=2.2)
                    # Fijar el eje Y de 0 a 110 para dar espacio visual
                    fig_level.update_yaxes(range=[0, 110])

                    if not df_filtered.empty:
                        fig_level.add_hline(
                            y=100,
                            line_dash="dash",
                            line_color="rgba(31,41,51,0.45)",
                            annotation_text="Capacidad máxima (100%)",
                            annotation_font_color=SUAVE,
                        )

                    st.plotly_chart(
                        estilo_figura(fig_level), width="stretch", theme=None
                    )

        with col_chart2:
            with st.container(border=True, key="tarjeta_presion"):
                etiqueta("Comportamiento de presión (calle)")
                fig_pressure = px.line(
                    df_filtered,
                    x="datetime",
                    y="pressure_psi",
                    labels={"datetime": "Fecha", "pressure_psi": "Presión (PSI)"},
                    markers=con_marcadores,
                )
                fig_pressure.update_traces(line_color=PRESION, line_width=2.2)
                fig_pressure.add_hline(
                    y=UMBRAL_FLUJO,
                    line_dash="dash",
                    line_color=OK,
                    annotation_text="Umbral de flujo",
                    annotation_font_color=OK,
                )
                st.plotly_chart(
                    estilo_figura(fig_pressure), width="stretch", theme=None
                )

        # mapa de calor de horas con suministro
        with st.container(border=True, key="tarjeta_mapa"):
            etiqueta("¿A qué horas llega el agua?")
            if df_filtered.empty:
                st.info("Sin datos suficientes para el mapa de calor.")
            else:
                tabla_horas = horas_suministro(df_filtered)
                st.markdown(resumen_mejores_horas(tabla_horas))
                st.plotly_chart(
                    figura_mapa_calor(tabla_horas), width="stretch", theme=None
                )
                st.caption(
                    "Porcentaje de lecturas con presión arriba del umbral de flujo, "
                    "por día y hora (hora del centro de México). Celdas grises: sin lecturas."
                )

        # opcion para ver base de datos
        st.write("")
        etiqueta("Registro histórico")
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
                width="stretch",
                hide_index=True,
                column_config={
                    "datetime": st.column_config.DatetimeColumn(
                        "Fecha (hora de México)", format="DD/MM/YYYY HH:mm:ss"
                    ),
                    "distance": st.column_config.NumberColumn(
                        "Distancia (cm)", format="%.1f"
                    ),
                    "water_level": st.column_config.NumberColumn(
                        "Nivel (m)", format="%.2f"
                    ),
                    "water_level_pct": st.column_config.NumberColumn(
                        "Nivel (%)", format="%.1f"
                    ),
                    "pressure": st.column_config.NumberColumn(
                        "Presión (lectura)", format="%.0f"
                    ),
                    "pressure_psi": st.column_config.NumberColumn(
                        "Presión (PSI)", format="%.1f"
                    ),
                },
            )

    panel_en_vivo(st.session_state.cliente)


# ---------------------------------------------------------------------------
# Página 2: Asistente IA
# ---------------------------------------------------------------------------
def pagina_asistente():
    cliente = st.session_state.cliente

    encabezado(
        "ASISTENTE IA",
        "Pregúntale al tinaco",
        "Consulta el nivel, la presión o el suministro del tinaco seleccionado.",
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

with st.sidebar:
    etiqueta("Opciones")
    st.selectbox(
        "Selecciona el tinaco (Client ID)",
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
