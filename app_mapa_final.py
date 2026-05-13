import streamlit as st
import pandas as pd
import folium
import re
from streamlit_folium import st_folium
from folium.plugins import MarkerCluster
from io import BytesIO

# ============================
# CARGAR DATOS
# ============================

df = pd.read_csv("datos_final_geodificados.csv")

df["fecha_fin_ad"] = pd.to_datetime(df["fecha_fin_ad"], errors="coerce")

hoy = pd.Timestamp.today()

df["estado_convenio"] = df["fecha_fin_ad"].apply(
    lambda x: "Vigente" if pd.notnull(x) and x >= hoy else "No vigente")

# ============================
# LIMPIAR ESTUDIOS
# ============================

def limpiar_estudios(texto):
    if pd.isna(texto):
        return []
    partes = re.split(r"[,;/]", texto)
    return [p.strip().upper() for p in partes if p.strip()]

df["estudios_lista"] = df["Estudios"].apply(limpiar_estudios)

# lista única de estudios
todos_estudios = sorted(set(sum(df["estudios_lista"], [])))

# ============================
# INTERFAZ
# ============================

st.title("Mapa de Empresas")

# FILTROS

estado = st.multiselect(
    "Estado del convenio",
    ["Vigente", "No vigente"])

estudios = st.multiselect(
    "Estudios",
    todos_estudios)

zona = st.text_input("Filtrar por código postal o ciudad")

# ============================
# FILTRADO
# ============================

df_filtrado = df.copy()

if estado:
    df_filtrado = df_filtrado[df_filtrado["estado_convenio"].isin(estado)]

if estudios:
    df_filtrado = df_filtrado[
        df_filtrado["estudios_lista"].apply(
            lambda lista: any(e in lista for e in estudios))]

if zona:

    # separar zonas por comas
    zonas = [z.strip() for z in zona.split(",") if z.strip()]

    # crear máscara vacía
    mascara = pd.Series(False, index=df_filtrado.index)

    # aplicar filtro para cada zona
    for z in zonas:
        mascara |= (
            df_filtrado["cp_final"].astype(str).str.contains(z, case=False, na=False) |
            df_filtrado["ciudad_final"].astype(str).str.contains(z, case=False, na=False)
        )

    df_filtrado = df_filtrado[mascara]

# ============================
# BOTÓN DESCARGA EXCEL
# ============================

def convertir_excel(df):
    columnas_eliminar = [
        "cp_final",
        "clave_unica",
        "latitud",
        "longitud",
        "geocodificacion_status",
        "direccion_redu",
        "direccion_limpia",
        "direccion",
        "ciudad",
        "Estudios"]

    df_exportar = df.drop(columns=columnas_eliminar, errors="ignore")

    output = BytesIO()

    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df_exportar.to_excel(writer, index=False, sheet_name='Resultados')

    return output.getvalue()

excel_data = convertir_excel(df_filtrado)

st.download_button(
    label="📥 Descargar resultados en Excel",
    data=excel_data,
    file_name="empresas_filtradas.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ============================
# MAPA
# ============================

mapa = folium.Map(
    location=[df["latitud"].mean(), df["longitud"].mean()],
    zoom_start=6)

cluster = MarkerCluster().add_to(mapa)

for _, row in df_filtrado.iterrows():
    
    color = "green" if row["estado_convenio"] == "Vigente" else "red"
    
    folium.Marker(
        location=[row["latitud"], row["longitud"]],
        popup=f"""
        <b>{row['Nombre Empresa']}</b><br>
        Estado: {row['estado_convenio']}<br>
        Estudios: {row['Estudios']}<br>
        Ciudad: {row['ciudad_final']}
        """,
        icon=folium.Icon(color=color)).add_to(cluster)

# ============================
# MOSTRAR MAPA
# ============================

st_folium(mapa, width=1000, height=600)