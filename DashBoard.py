import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px
import time

st.set_page_config(page_title="Dashboard IoT - Tinaco", layout="wide")
st.title("💧 Dashboard IoT: Nivel y Presión de Agua")
st.markdown(
    "Visualización en tiempo real del estado del tinaco y la presión de la red hidráulica."
)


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

    return df


# carga base de datos
try:
    df = load_data("iot.db")
except Exception as e:
    st.error(f"Error al conectar con la base de datos: {e}")
    st.stop()

# barra lateral - streamlit
st.sidebar.header("⚙️ Opciones")
clientes = df["client_id"].unique()
cliente_seleccionado = st.sidebar.selectbox(
    "Selecciona el Tinaco (Client ID)", clientes
)

df_filtered = df[df["client_id"] == cliente_seleccionado].sort_values("datetime")

# semaforo para ver si entra agua
st.markdown(f"### Estado actual del sistema: `{cliente_seleccionado}`")
col1, col2, col3, col4 = st.columns(4)

if not df_filtered.empty:
    ultimo_dato = df_filtered.iloc[-1]
    presion_actual = ultimo_dato["pressure_psi"]

    # consideramos 22 para que se considere que hay flujo
    umbral_flujo = 22.0

    if presion_actual >= umbral_flujo:
        estado_suministro = "🟢 Entrando agua"
    else:
        estado_suministro = "🔴 Sin suministro"

    col1.metric(
        label="Nivel de Agua Actual", value=f"{ultimo_dato['water_level_pct']:.1f} %"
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
    fig_level = px.line(
        df_filtered,
        x="datetime",
        y="water_level_pct",
        labels={"datetime": "Fecha", "water_level_pct": "Nivel (%)"},
        markers=True,
    )
    fig_level.update_traces(line_color="#1f77b4")

    # Fijar el eje Y de 0 a 110 para dar espacio visual en la gráfica de porcentaje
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
        y=umbral_flujo,
        line_dash="dash",
        line_color="green",
        annotation_text="Umbral de flujo",
    )

    st.plotly_chart(fig_pressure, use_container_width=True)

# opcion para ver base de datos
st.markdown("### 📋 Registro Histórico")
if st.checkbox("Mostrar tabla de mediciones"):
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

# logica de actualizacion automatica
st.sidebar.markdown("---")
st.sidebar.subheader("🔄 Actualización Automática")
auto_refresh = st.sidebar.checkbox("Activar auto-refresco", value=True)
refresh_time = st.sidebar.slider("Segundos entre actualizaciones", 1, 30, 5)

if auto_refresh:
    time.sleep(refresh_time)
    st.rerun()
