"""Mapa interactivo de compromisos en espacios de diálogo (un punto por compromiso).

Uso (desde la carpeta del proyecto):
    .venv/bin/python scripts/mapa1_puntos.py

Lee:     datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv
Guarda:  mapas/mapa1_puntos.html
"""

import html
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

COLORES = {"PIP": "#1f77b4", "ACTIVIDAD": "#d62728"}  # azul / rojo


def cargar_compromisos():
    # El archivo viene en latin-1 (no UTF-8) y separado por punto y coma.
    df = pd.read_csv(CSV, encoding="latin-1", sep=";")

    # Limpieza de coordenadas (errores de tipeo en la fuente):
    # 1) Algunas latitudes traen un "?" delante ("?-14.8818", Puno).
    lat = df["LATITUD"].astype(str).str.replace("?", "", regex=False).str.strip()
    df["lat"] = pd.to_numeric(lat, errors="coerce")
    df["lon"] = pd.to_numeric(df["LONGITUD"], errors="coerce")
    # 2) Algunas latitudes están sin el signo menos (3.48972, distrito Tigre, Loreto).
    #    Todo el Perú está al sur del ecuador, así que la latitud debe ser negativa.
    df.loc[df["lat"] > 0, "lat"] *= -1

    return df


def popup(fila):
    texto = (
        f"<b>Caso:</b> {html.escape(str(fila['NOMBRE DEL CASO']))}<br>"
        f"<b>Región:</b> {html.escape(str(fila['REGIÓN']))}<br>"
        f"<b>Tipo de compromiso:</b> {html.escape(str(fila['TIPO DE COMPROMISO']))}"
    )
    return folium.Popup(texto, max_width=350)


def main():
    df = cargar_compromisos()
    validos = df.dropna(subset=["lat", "lon"])

    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")

    # Muchos compromisos comparten la misma coordenada; el agrupador los separa
    # al hacer zoom o clic para que todos se puedan ver y abrir.
    grupo = MarkerCluster(name="Compromisos").add_to(mapa)
    for _, fila in validos.iterrows():
        color = COLORES.get(fila["TIPO DE COMPROMISO"], "gray")
        folium.CircleMarker(
            location=[fila["lat"], fila["lon"]],
            radius=6,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=popup(fila),
            tooltip=str(fila["TIPO DE COMPROMISO"]),
        ).add_to(grupo)

    leyenda = """
    <div style="position: fixed; bottom: 25px; left: 25px; z-index: 9999;
                background: white; padding: 8px 12px; border-radius: 6px;
                box-shadow: 0 1px 4px rgba(0,0,0,.3); font: 13px sans-serif;">
      <b>Tipo de compromiso</b><br>
      <span style="color:#1f77b4;">&#9679;</span> PIP (proyecto de inversión)<br>
      <span style="color:#d62728;">&#9679;</span> Actividad
    </div>
    """
    mapa.get_root().html.add_child(folium.Element(leyenda))

    SALIDA.parent.mkdir(exist_ok=True)
    mapa.save(SALIDA)

    print(f"Filas en el CSV:      {len(df)}")
    print(f"Puntos en el mapa:    {len(validos)}")
    print(f"Sin coordenadas:      {len(df) - len(validos)}")
    print(f"Mapa guardado en:     {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
