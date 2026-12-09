# tablero de asteroides que pasan cerca de la tierra
# datos: API NeoWs de la NASA (https://api.nasa.gov)
# correr local:  streamlit run app.py

import datetime as dt

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(page_title="Asteroides cerca de la Tierra", layout="wide")

# colores del curso
GRIS = "#B9C3D1"
AZUL = "#1C4C9A"
VARIOS = ["#E69F00", "#56B4E9", "#009E73", "#0072B2"]

URL = "https://api.nasa.gov/neo/rest/v1/feed"
DIAS = 56  

st.title("Asteroides que pasan cerca de la Tierra")
st.caption("Datos de la NASA (NeoWs) de las últimas 8 semanas.")


# ---------- token ----------
# en mi compu sale de .streamlit/secrets.toml y en streamlit cloud de la seccion Secrets
try:
    TOKEN = st.secrets["nasa_token"]
except Exception:
    st.error("No encontré el token de la NASA. Agrégalo en .streamlit/secrets.toml "
             "o en la sección Secrets de Streamlit Cloud como: nasa_token = \"...\"")
    st.stop()


# ---------- consulta a la api (con cache) ----------
@st.cache_data(ttl=3600, show_spinner="Consultando a la NASA...")
def traer_datos(token, fin, dias):
    filas = []
    inicio = fin - dt.timedelta(days=dias - 1)
    # se pide de 7 en 7 dias
    while inicio <= fin:
        hasta = min(inicio + dt.timedelta(days=6), fin)
        params = {"start_date": inicio.isoformat(), "end_date": hasta.isoformat(), "api_key": token}
        r = requests.get(URL, params=params, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"La API respondió con código {r.status_code}")

        for dia, lista in r.json()["near_earth_objects"].items():
            for neo in lista:
                metros = neo["estimated_diameter"]["meters"]
                cerca = neo["close_approach_data"][0]
                filas.append({
                    "nombre": neo["name"],
                    "fecha": cerca["close_approach_date"],
                    "diametro_m": (metros["estimated_diameter_min"] + metros["estimated_diameter_max"]) / 2,
                    "velocidad_kms": float(cerca["relative_velocity"]["kilometers_per_second"]),
                    "distancia_mkm": float(cerca["miss_distance"]["kilometers"]) / 1_000_000,
                    "peligroso": neo["is_potentially_hazardous_asteroid"],
                })
        inicio = hasta + dt.timedelta(days=1)
    return pd.DataFrame(filas)


try:
    df = traer_datos(TOKEN, dt.date.today(), DIAS)
except requests.exceptions.RequestException:
    st.error("No me pude conectar con la API de la NASA. Revisa tu internet e intenta más tarde.")
    st.stop()
except RuntimeError as e:
    st.error(f"{e}. Si es 403, el token está mal; si es 429, se acabaron las consultas por ahora.")
    st.stop()
except (KeyError, ValueError):
    st.error("La API respondió algo que no esperaba. Intenta más tarde.")
    st.stop()

if df.empty:
    st.warning("La API no regresó asteroides para estas fechas.")
    st.stop()

# limpieza
df = df.dropna().drop_duplicates(subset=["nombre", "fecha"])
df["fecha"] = pd.to_datetime(df["fecha"])

# categoria por tamaño (4 grupos)
cortes = [0, 50, 150, 500, float("inf")]
grupos = ["Pequeño (<50 m)", "Mediano (50-150 m)", "Grande (150-500 m)", "Muy grande (>500 m)"]
df["tamano"] = pd.cut(df["diametro_m"], bins=cortes, labels=grupos)


# ---------- controles ----------
st.sidebar.header("Filtros")

fmin, fmax = df["fecha"].min().date(), df["fecha"].max().date()
rango = st.sidebar.date_input("Rango de fechas", (fmin, fmax), min_value=fmin, max_value=fmax)
if len(rango) != 2:  # mientras eligen la segunda fecha
    st.info("Elige la fecha final del rango.")
    st.stop()

tamanos = st.sidebar.multiselect("Tamaño", grupos, default=grupos)
tamanos = [g for g in grupos if g in tamanos]  # que siempre salgan en orden de chico a grande
solo_peligrosos = st.sidebar.checkbox("Solo potencialmente peligrosos")

f = df[(df["fecha"].dt.date >= rango[0]) & (df["fecha"].dt.date <= rango[1])]
f = f[f["tamano"].isin(tamanos)]
if solo_peligrosos:
    f = f[f["peligroso"]]

if f.empty:
    st.warning("No hay asteroides con esos filtros. Prueba con otro rango o tamaño.")
    st.stop()


# ---------- indicadores ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Asteroides", f"{len(f):,}")
c2.metric("Más grande", f"{f['diametro_m'].max():,.0f} m")
c3.metric("Más cercano", f"{f['distancia_mkm'].min():.2f} M km", help="Millones de km")
c4.metric("Peligrosos", f"{f['peligroso'].mean() * 100:.1f} %")


# ---------- graficas ----------
col1, col2 = st.columns(2)

# 1) distribucion: velocidad
mediana = f["velocidad_kms"].median()
rapido = f["velocidad_kms"].max()
g1 = px.histogram(f, x="velocidad_kms", nbins=30, color_discrete_sequence=[AZUL])
g1.update_layout(
    title=f"La mitad pasa a menos de {mediana:.0f} km/s,<br>pero el más rápido llega a {rapido:.0f} km/s",
    xaxis_title="Velocidad relativa (km/s)", yaxis_title="Número de asteroides", bargap=0.05)
col1.plotly_chart(g1, width="stretch")

# 2) comparacion: cuantos hay de cada tamaño
conteo = f["tamano"].value_counts().reindex(tamanos).fillna(0).reset_index()
conteo.columns = ["tamano", "cantidad"]
top = conteo.loc[conteo["cantidad"].idxmax(), "tamano"]
conteo["color"] = conteo["tamano"].apply(lambda t: AZUL if t == top else GRIS)
g2 = px.bar(conteo, x="tamano", y="cantidad", color="color", color_discrete_map="identity")
g2.update_layout(title=f"Los más comunes son<br>los de tamaño {top.split(' (')[0].lower()}",
                 xaxis_title="Tamaño estimado (diámetro)", yaxis_title="Número de asteroides",
                 showlegend=False, xaxis={"categoryorder": "array", "categoryarray": tamanos})
col2.plotly_chart(g2, width="stretch")

col3, col4 = st.columns(2)

# 3) relacion: tamaño vs distancia
f2 = f.copy()
f2["tipo"] = f2["peligroso"].map({True: "Potencialmente peligroso", False: "No peligroso"})
r = f2["diametro_m"].corr(f2["distancia_mkm"]) if len(f2) > 2 else 0
if pd.isna(r):
    r = 0
fuerza = "casi no se relacionan" if abs(r) < 0.3 else "se relacionan"
g3 = px.scatter(f2, x="diametro_m", y="distancia_mkm", color="tipo", log_x=True,
                color_discrete_map={"Potencialmente peligroso": AZUL, "No peligroso": GRIS},
                hover_name="nombre")
g3.update_layout(title=f"El tamaño y qué tan cerca pasan<br>{fuerza} (r = {r:.2f})",
                 xaxis_title="Diámetro estimado (m, escala log)",
                 yaxis_title="Distancia mínima (millones de km)", legend_title="",
                 legend={"orientation": "h", "y": -0.25})
col3.plotly_chart(g3, width="stretch")

# 4) evolucion: asteroides por dia
por_dia = f.groupby("fecha").size().reset_index(name="cantidad")
pico = por_dia.loc[por_dia["cantidad"].idxmax()]
g4 = px.line(por_dia, x="fecha", y="cantidad", markers=True, color_discrete_sequence=[AZUL])
g4.update_layout(title=f"El día con más acercamientos fue el {pico['fecha']:%d/%m}<br>con {pico['cantidad']} asteroides",
                 xaxis_title="Fecha de acercamiento", yaxis_title="Asteroides por día")
col4.plotly_chart(g4, width="stretch")

with st.expander("Ver datos"):
    st.dataframe(f.sort_values("fecha"), width="stretch")
