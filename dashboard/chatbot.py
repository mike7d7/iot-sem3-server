import math

import pandas as pd
import streamlit as st
from openai import OpenAI

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
API_KEY = "HIDDEN_API_KEY"
MODELO_POR_DEFECTO = "gemini-3.5-flash-lite"
# BASE_URL = "http://localhost:8080/v1"
# API_KEY = "dummy-key"
# MODELO_POR_DEFECTO = "Inkling-2-Mini-UD-IQ1_S.gguf"

MAX_MENSAJES_HISTORIAL = 10
VENTANA_RESUMEN_H = 24  # horas que se resumen para el modelo
INTERVALO_RESUMEN = "30min"  # agregación del historial que se manda al modelo
MINUTOS_SENSOR_INACTIVO = 10

SUGERENCIAS = [
    "¿Hay agua ahora?",
    "¿A qué hora llegó agua por última vez?",
    "¿Cuánto tiempo le queda al tinaco?",
    "Resume las últimas 24 horas",
]


# ---------------------------------------------------------------------------
# Cliente y modelo (se crean una sola vez, no en cada rerun)
# ---------------------------------------------------------------------------
@st.cache_resource
def get_client():
    return OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=60)


@st.cache_data(ttl=300)
def detectar_modelo():
    return MODELO_POR_DEFECTO  # por ahora hardcodeado


# ---------------------------------------------------------------------------
# Contexto: los cálculos se hacen en pandas, NO en el modelo
# (los modelos locales pequeños se equivocan mucho con aritmética)
# ---------------------------------------------------------------------------
def _fmt(ts):
    return ts.strftime("%d/%m/%Y %H:%M")


def resumen_estadistico(df, umbral_flujo):
    ultimo = df.iloc[-1]
    t_fin = ultimo["datetime"]
    lineas = []

    # Frescura del dato: ¿el sensor sigue reportando?
    # (los timestamps se convierten con unit="s", o sea en UTC)
    ahora = pd.Timestamp.now(tz="UTC").tz_localize(None)
    minutos = (ahora - t_fin).total_seconds() / 60
    if minutos > MINUTOS_SENSOR_INACTIVO:
        lineas.append(
            f"ADVERTENCIA: la última lectura tiene {minutos:.0f} min de antigüedad; "
            "el sensor podría estar desconectado."
        )

    # Capacidad en litros (supone radius y max_height en metros)
    try:
        cap_l = math.pi * ultimo["radius"] ** 2 * ultimo["max_height"] * 1000
        litros = cap_l * ultimo["water_level_pct"] / 100
        lineas.append(f"Volumen aproximado: {litros:.0f} L de {cap_l:.0f} L")
    except Exception:
        pass

    # Suministro en la ventana
    ventana = df[df["datetime"] >= t_fin - pd.Timedelta(hours=VENTANA_RESUMEN_H)]
    con_flujo = ventana["pressure_psi"] >= umbral_flujo
    if len(ventana):
        lineas.append(
            f"Últimas {VENTANA_RESUMEN_H} h: hubo suministro en el "
            f"{con_flujo.mean() * 100:.0f} % de las lecturas"
        )
        lineas.append(
            f"Presión en {VENTANA_RESUMEN_H} h: mín {ventana['pressure_psi'].min():.1f}, "
            f"máx {ventana['pressure_psi'].max():.1f}, "
            f"promedio {ventana['pressure_psi'].mean():.1f} PSI"
        )
        lineas.append(
            f"Nivel en {VENTANA_RESUMEN_H} h: mín {ventana['water_level_pct'].min():.1f} %, "
            f"máx {ventana['water_level_pct'].max():.1f} %"
        )

    con_agua = df[df["pressure_psi"] >= umbral_flujo]
    if con_agua.empty:
        lineas.append("No hay ninguna lectura con suministro en el historial.")
    else:
        lineas.append(
            f"Última lectura con suministro: {_fmt(con_agua['datetime'].iloc[-1])}"
        )

    # Tendencia de la última hora y estimación de vaciado
    hora = df[df["datetime"] >= t_fin - pd.Timedelta(hours=1)]
    if len(hora) >= 2:
        horas = (
            hora["datetime"].iloc[-1] - hora["datetime"].iloc[0]
        ).total_seconds() / 3600
        if horas > 0:
            tasa = (
                hora["water_level_pct"].iloc[-1] - hora["water_level_pct"].iloc[0]
            ) / horas
            if abs(tasa) < 0.5:
                lineas.append("Tendencia última hora: nivel estable")
            elif tasa > 0:
                lineas.append(f"Tendencia última hora: llenándose a {tasa:.1f} %/h")
            else:
                restante = ultimo["water_level_pct"] / -tasa
                lineas.append(
                    f"Tendencia última hora: vaciándose a {-tasa:.1f} %/h; "
                    f"a ese ritmo se vacía en ~{restante:.1f} h"
                )

    return "\n".join(f"- {l}" for l in lineas)


def historial_agregado(df):
    """Promedios por intervalo de las últimas horas, en vez de solo 10 lecturas crudas."""
    t_fin = df["datetime"].iloc[-1]
    ventana = df[df["datetime"] >= t_fin - pd.Timedelta(hours=VENTANA_RESUMEN_H)]
    agg = (
        ventana.set_index("datetime")[["water_level_pct", "pressure_psi"]]
        .resample(INTERVALO_RESUMEN)
        .mean()
        .dropna()
        .round(1)
        .reset_index()
    )
    agg["datetime"] = agg["datetime"].dt.strftime("%d/%m %H:%M")
    agg.columns = ["inicio", "nivel_%", "presion_psi"]
    return agg.to_string(index=False)


def construir_contexto(df_cliente, cliente, umbral_flujo):
    reglas = """Eres el asistente del dashboard IoT de un tinaco de agua en una vivienda.
Responde en español, breve y claro (máximo 4 oraciones salvo que pidan detalle).
Usa SOLO los datos de abajo; no inventes valores. Si algo no está en los datos, dilo.
No hagas cálculos propios si el dato ya viene calculado en el resumen.

Glosario:
- Nivel (%): qué tan lleno está el tinaco (100 % = lleno).
- Presión (PSI): presión de la red de la calle en la entrada de la casa.
- Hay suministro (entra agua de la red) cuando la presión supera el umbral de flujo."""

    if df_cliente is None or df_cliente.empty:
        return f"{reglas}\n\nNo hay registros para el tinaco {cliente}."

    ultimo = df_cliente.iloc[-1]
    estado = (
        "HAY suministro" if ultimo["pressure_psi"] >= umbral_flujo else "SIN suministro"
    )

    return f"""{reglas}

## Estado actual
Tinaco: {cliente}
Nivel: {ultimo['water_level_pct']:.1f} %
Presión: {ultimo['pressure_psi']:.1f} PSI ({estado}; umbral {umbral_flujo} PSI)
Última lectura: {_fmt(ultimo['datetime'])} (UTC)

## Resumen calculado
{resumen_estadistico(df_cliente, umbral_flujo)}

## Promedios cada {INTERVALO_RESUMEN} (últimas {VENTANA_RESUMEN_H} h)
{historial_agregado(df_cliente)}
"""


# ---------------------------------------------------------------------------
# UI del chat
# ---------------------------------------------------------------------------
def _stream_respuesta(mensajes):
    stream = get_client().chat.completions.create(
        model=detectar_modelo(),
        messages=mensajes,
        temperature=0.3,
        stream=True,
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def render_chatbot(df_filtered, cliente, umbral_flujo):
    # Un historial independiente por tinaco
    if "chat_msgs" not in st.session_state:
        st.session_state.chat_msgs = {}
    msgs = st.session_state.chat_msgs.setdefault(cliente, [])

    col_info, col_btn = st.columns([4, 1])
    col_info.caption(f"Modelo: `{detectar_modelo()}` · Tinaco: `{cliente}`")
    if col_btn.button("🗑️ Limpiar chat", use_container_width=True):
        msgs.clear()
        st.rerun()

    for msg in msgs:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Preguntas sugeridas (solo con el chat vacío)
    # Se dibujan dentro de un contenedor para poder quitarlas en cuanto se envía
    # el primer mensaje (si no, siguen en pantalla mientras responde el modelo)
    slot_sugerencias = st.empty()
    sugerencia = None
    if not msgs:
        with slot_sugerencias.container():
            cols = st.columns(len(SUGERENCIAS))
            for i, (col, texto) in enumerate(zip(cols, SUGERENCIAS)):
                if col.button(texto, key=f"sug_{i}", use_container_width=True):
                    sugerencia = texto

    prompt = (
        st.chat_input("Pregunta sobre el nivel o la presión del tinaco...")
        or sugerencia
    )
    if not prompt:
        return

    slot_sugerencias.empty()

    msgs.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # El contexto se arma en cada pregunta, con los datos más recientes
    contexto = construir_contexto(df_filtered, cliente, umbral_flujo)

    # Recortar historial y asegurar que empiece con "user"
    # (muchas plantillas de chat locales fallan si empieza con "assistant")
    historial = msgs[-MAX_MENSAJES_HISTORIAL:]
    while historial and historial[0]["role"] != "user":
        historial = historial[1:]
    mensajes = [{"role": "system", "content": contexto}] + historial

    with st.chat_message("assistant"):
        try:
            texto = st.write_stream(_stream_respuesta(mensajes))
        except Exception as e:
            st.error(f"No pude conectar con el modelo local: {e}")
            msgs.pop()  # no dejar una pregunta sin respuesta en el historial
            return

    msgs.append({"role": "assistant", "content": texto})
