"""Tablero en un solo archivo: index.html en la raíz del repositorio.

Uso (desde la carpeta del proyecto):
    .venv/bin/python scripts/tablero.py

Necesita que antes se hayan ejecutado:
    scripts/descargar_datos.py   (datos/)
    scripts/mapa3_raster.py      (datos/lima_ppp_2020_1km.tif y mapas/indicadores.csv)

Arma cuatro mapas de folium con OpenStreetMap de fondo y los pone uno debajo
del otro en una sola página, cada uno dentro de un <iframe srcdoc>, de modo que
todo queda en un solo archivo HTML.
"""

import html
import re
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap

from mapa1_puntos import cargar_compromisos
from mapa2_coropleta import CLASES, COLORES, GADM, GRIS, clave

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
DISTRITOS = DATOS / "gadm41_PER_3.json"
GRILLA_2020 = DATOS / "lima_ppp_2020_1km.tif"
INDICADORES = RAIZ / "mapas" / "indicadores.csv"
SALIDA = RAIZ / "index.html"

CENTRO_PERU = [-9.2, -75.0]
COLOR_PIP, COLOR_ACT = "#1f77b4", "#d62728"

# GADM escribe algunos departamentos sin espacios
NOMBRES_DEPTO = {"LaLibertad": "La Libertad", "MadredeDios": "Madre de Dios",
                 "SanMartín": "San Martín", "LimaProvince": "Lima Metropolitana",
                 "Lima": "Lima (provincias)"}


def nombre_legible(nombre):
    """'SanJuandeLurigancho' -> 'San Juan de Lurigancho' (GADM pega las palabras)."""
    s = re.sub(r"(?<=[a-zñáéíóú])(?=[A-ZÁÉÍÓÚÑ])", " ", str(nombre))
    s = re.sub(r"(?<=[a-zñáéíóú]{3})(de|del)(?= [A-ZÁÉÍÓÚÑ])", r" \1", s)
    return s


def miles(x):
    return f"{x:,.0f}"


def nuevo_mapa(**kwargs):
    return folium.Map(tiles="OpenStreetMap", control_scale=True, **kwargs)


# ---------------------------------------------------------------- mapa 1
def mapa_puntos(df):
    from folium.plugins import MarkerCluster

    m = nuevo_mapa(location=CENTRO_PERU, zoom_start=5)
    grupo = MarkerCluster(name="Compromisos").add_to(m)
    for _, f in df.iterrows():
        color = COLOR_PIP if f["TIPO DE COMPROMISO"] == "PIP" else COLOR_ACT
        texto = (f"<b>Caso:</b> {html.escape(str(f['NOMBRE DEL CASO']))}<br>"
                 f"<b>Región:</b> {html.escape(str(f['REGIÓN']))}<br>"
                 f"<b>Tipo de compromiso:</b> {html.escape(str(f['TIPO DE COMPROMISO']))}")
        folium.CircleMarker([f["lat"], f["lon"]], radius=6, color=color, fill=True,
                            fill_color=color, fill_opacity=0.8,
                            popup=folium.Popup(texto, max_width=350),
                            tooltip=str(f["TIPO DE COMPROMISO"])).add_to(grupo)
    leyenda(m, "Tipo de compromiso",
            [(COLOR_PIP, "PIP (proyecto de inversión)"), (COLOR_ACT, "Actividad")], punto=True)
    return m


# ---------------------------------------------------------------- mapa 2
def mapa_calor(df):
    m = nuevo_mapa(location=CENTRO_PERU, zoom_start=5)
    HeatMap(df[["lat", "lon"]].values.tolist(), name="Concentración de compromisos",
            radius=22, blur=18, min_opacity=0.35).add_to(m)
    return m


# ---------------------------------------------------------------- mapa 3
def mapa_coropleta(df):
    conteo = df.groupby("REGIÓN").size().rename("compromisos").reset_index()
    conteo["clave"] = conteo["REGIÓN"].map(clave)
    deptos = gpd.read_file(GADM)
    deptos["clave"] = deptos["NAME_1"].map(clave)
    deptos = deptos.merge(conteo[["clave", "compromisos"]], on="clave", how="left")
    deptos["departamento"] = deptos["NAME_1"].map(lambda n: NOMBRES_DEPTO.get(n, n))
    deptos["dato"] = deptos["compromisos"].map(
        lambda n: "Sin compromisos" if pd.isna(n) else f"{int(n)} compromisos")
    deptos["geometry"] = deptos.geometry.simplify(0.01, preserve_topology=True)

    def color(n):
        if pd.isna(n):
            return GRIS
        for (minimo, maximo, _), c in zip(CLASES, COLORES):
            if minimo <= n <= maximo:
                return c
        return GRIS

    deptos["color"] = deptos["compromisos"].map(color)
    m = nuevo_mapa(location=CENTRO_PERU, zoom_start=5)
    folium.GeoJson(
        deptos[["departamento", "dato", "color", "geometry"]],
        name="Compromisos por departamento",
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "white",
                                  "weight": 1, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": "#333333", "fillOpacity": 0.9},
        tooltip=folium.GeoJsonTooltip(fields=["departamento", "dato"],
                                      aliases=["Departamento:", "Compromisos:"]),
    ).add_to(m)
    leyenda(m, "Número de compromisos",
            [(c, etq) for c, (_, _, etq) in zip(COLORES, CLASES)] + [(GRIS, "Sin datos")])
    return m


# ---------------------------------------------------------------- mapa 4
def mapa_region():
    distritos = gpd.read_file(DISTRITOS)
    lima = distritos[distritos["NAME_1"].isin(["Lima", "LimaProvince"])].copy()
    ind = pd.read_csv(INDICADORES)
    lima = lima.merge(ind, left_on="GID_3", right_on="id_gadm")
    lima["geometry"] = lima.geometry.simplify(0.002, preserve_topology=True)
    lima["nombre"] = lima["distrito"].map(nombre_legible)
    lima["prov"] = lima["provincia"].map(nombre_legible)
    lima["p2000"] = lima["pob_2000"].map(miles)
    lima["p2020"] = lima["pob_2020"].map(miles)
    lima["cambio"] = lima["cambio_pct"].map(lambda x: f"{x:+.1f} %")
    lima["dens"] = lima["densidad_2020"].map(lambda x: f"{x:,.1f} hab/km²")

    sur, oeste, norte, este = lima.total_bounds[[1, 0, 3, 2]]
    m = nuevo_mapa()
    m.fit_bounds([[sur, oeste], [norte, este]])

    # Capa 1: grilla de población 2020 (raster recortado de WorldPop)
    cortes = [0, 10, 100, 500, 1000, 5000]
    colores_pob = ["#ffffb2", "#fed976", "#feb24c", "#fd8d3c", "#f03b20", "#bd0026"]
    with rasterio.open(GRILLA_2020) as src:
        arr = src.read(1)
        nodata = src.nodata
        b = src.bounds
    valido = (arr != nodata) & (arr > 0)
    rgba = np.zeros(arr.shape + (4,), dtype=np.uint8)
    clase = np.digitize(arr, cortes[1:])  # 0..5
    for i, hexa in enumerate(colores_pob):
        r, g, bl = (int(hexa[j:j + 2], 16) for j in (1, 3, 5))
        sel = valido & (clase == i)
        rgba[sel] = [r, g, bl, 90 if i == 0 else 215]  # la clase más baja, casi transparente
    folium.raster_layers.ImageOverlay(
        rgba, bounds=[[b.bottom, b.left], [b.top, b.right]], mercator_project=True,
        name="Grilla de población 2020 (WorldPop, ~1 km)", show=True,
    ).add_to(m)
    etiquetas_pob = ["Menos de 10", "10 – 100", "100 – 500", "500 – 1 000",
                     "1 000 – 5 000", "Más de 5 000"]
    leyenda(m, "Personas por celda de ~1 km² (2020)", list(zip(colores_pob, etiquetas_pob)),
            lado="right")

    # Capa 2: cambio porcentual por distrito
    limites = [-100, -20, -5, 5, 20, 50, 1e9]
    colores_cambio = ["#b2182b", "#ef8a62", "#f7f7f7", "#9ecae1", "#4292c6", "#08519c"]

    def color_cambio(x):
        for i in range(len(colores_cambio)):
            if limites[i] < x <= limites[i + 1]:
                return colores_cambio[i]
        return GRIS

    lima["color"] = lima["cambio_pct"].map(color_cambio)
    folium.GeoJson(
        lima[["nombre", "prov", "p2000", "p2020", "cambio", "dens", "color", "geometry"]],
        name="Cambio de población por distrito, 2000–2020",
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "#555555",
                                  "weight": 0.6, "fillOpacity": 0.75},
        highlight_function=lambda f: {"weight": 2.5, "color": "#000000"},
        tooltip=folium.GeoJsonTooltip(
            fields=["nombre", "prov", "p2000", "p2020", "cambio", "dens"],
            aliases=["Distrito:", "Provincia:", "Población 2000:", "Población 2020:",
                     "Cambio:", "Densidad 2020:"]),
        show=False,
    ).add_to(m)
    leyenda(m, "Cambio por distrito 2000–2020<br><small>(capa que se prende y apaga)</small>",
            list(zip(colores_cambio, ["Pierde más de 20 %", "Pierde 5 – 20 %", "Estable (±5 %)",
                                      "Crece 5 – 20 %", "Crece 20 – 50 %", "Crece más de 50 %"])))
    folium.LayerControl(collapsed=False).add_to(m)
    return m


# ---------------------------------------------------------------- utilidades
def leyenda(m, titulo, items, punto=False, lado="left"):
    filas = "".join(
        f'<div><span style="display:inline-block;width:12px;height:12px;margin-right:6px;'
        f'vertical-align:middle;background:{c};border:1px solid #999;'
        f'{"border-radius:50%;" if punto else ""}"></span>{etq}</div>'
        for c, etq in items)
    caja = (f'<div style="position:fixed;bottom:24px;{lado}:12px;z-index:9999;background:white;'
            f'padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);'
            f'font:12px/1.5 sans-serif;"><b>{titulo}</b>{filas}</div>')
    m.get_root().html.add_child(folium.Element(caja))


def incrustar(m, alto=560):
    """Devuelve el mapa como un <iframe srcdoc> autocontenido."""
    doc = html.escape(m.get_root().render(), quote=True)
    return f'<iframe srcdoc="{doc}" style="height:{alto}px" loading="lazy"></iframe>'


# ---------------------------------------------------------------- página
def main():
    df = cargar_compromisos()
    ind = pd.read_csv(INDICADORES)

    n = len(df)
    n_deptos = df["REGIÓN"].nunique()
    top = df["REGIÓN"].value_counts()
    pob_2000, pob_2020 = ind["pob_2000"].sum(), ind["pob_2020"].sum()
    crec = (pob_2020 - pob_2000) / pob_2000 * 100

    cifras = [
        (f"{n}", "compromisos abiertos", "en espacios de diálogo, junio 2026"),
        (f"{n_deptos} de 25", "departamentos", "con al menos un compromiso"),
        (f"{top.iloc[0]}", top.index[0].title(), f"{top.iloc[0] / n:.0%} del total de compromisos"),
        (f"{pob_2020 / 1e6:.1f} M", "habitantes en Lima (2020)",
         f"{crec:+.0f} % frente a 2000 · WorldPop"),
    ]

    secciones = [
        ("1. Compromisos", "Un punto por compromiso. Los puntos que comparten lugar se agrupan: "
         "acércate o haz clic en un grupo para separarlos, y en un punto para ver su detalle.",
         mapa_puntos(df)),
        ("2. Dónde se concentran", "Mapa de calor de los mismos 506 puntos: más intenso donde hay "
         "más compromisos juntos.", mapa_calor(df)),
        ("3. Compromisos por departamento", "Pasa el cursor sobre un departamento para ver su dato.",
         mapa_coropleta(df)),
        ("4. Departamento de Lima: población", "La grilla muestra la población de 2020 en celdas de "
         "~1 km. Prende la capa de cambio por distrito en el control de la esquina superior derecha "
         "y pasa el cursor sobre un distrito para ver sus cifras.", mapa_region()),
    ]

    tarjetas = "".join(
        f'<div class="cifra"><div class="valor">{v}</div><div class="etq">{e}</div>'
        f'<div class="nota">{nota}</div></div>' for v, e, nota in cifras)
    cuerpo = "".join(
        f'<section><h2>{t}</h2><p>{d}</p>{incrustar(m)}</section>' for t, d, m in secciones)

    pagina = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos y población</title>
<style>
  body {{ margin: 0; background: #f4f5f7; color: #222; font-family: -apple-system, "Segoe UI", Roboto, sans-serif; }}
  main {{ max-width: 1100px; margin: 0 auto; padding: 24px 16px 40px; }}
  h1 {{ font-size: 28px; margin: 0 0 4px; }}
  .sub {{ color: #555; margin: 0 0 20px; }}
  .cifras {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 28px; }}
  .cifra {{ background: white; border-radius: 10px; padding: 14px 16px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
  .valor {{ font-size: 30px; font-weight: 700; color: #a50f15; }}
  .etq {{ font-weight: 600; margin-top: 2px; }}
  .nota {{ font-size: 13px; color: #666; margin-top: 2px; }}
  section {{ background: white; border-radius: 10px; padding: 16px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
  h2 {{ font-size: 19px; margin: 0 0 4px; }}
  section p {{ margin: 0 0 12px; color: #555; font-size: 14px; }}
  iframe {{ width: 100%; border: 0; border-radius: 6px; display: block; }}
  footer {{ font-size: 13px; color: #555; line-height: 1.6; border-top: 1px solid #ddd; padding-top: 16px; }}
  footer a {{ color: #1f5fa8; }}
</style>
</head>
<body>
<main>
  <h1>Compromisos en espacios de diálogo y población</h1>
  <p class="sub">Perú, junio 2026 · Departamento de Lima, 2000 – 2020</p>
  <div class="cifras">{tarjetas}</div>
  {cuerpo}
  <footer>
    <b>Fuentes</b><br>
    Compromisos: <a href="https://www.datosabiertos.gob.pe/" target="_blank">Plataforma Nacional de Datos Abiertos</a>,
    «Compromisos Abiertos en Espacios de Diálogo», junio 2026.<br>
    Límites de departamentos y distritos: <a href="https://gadm.org/" target="_blank">GADM 4.1</a>.<br>
    Población: <a href="https://www.worldpop.org/" target="_blank">WorldPop</a>, estimaciones a 1 km (ppp) 2000 y 2020,
    sin ajuste a cifras oficiales.<br>
    Mapa de fondo: © colaboradores de <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>.<br>
    <b>Notas:</b> en el CSV se corrigieron dos errores de tipeo en las coordenadas (un «?» delante de la latitud en 29 filas
    de Puno y un signo menos faltante en 13 filas de Loreto). El conteo por departamento usa la columna REGIÓN.
    Lima no incluye el Callao.
  </footer>
</main>
</body>
</html>
"""
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Tablero guardado en {SALIDA.relative_to(RAIZ)} "
          f"({SALIDA.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
