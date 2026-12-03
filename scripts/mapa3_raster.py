"""Población por distrito del departamento de Lima a partir de WorldPop (2000 y 2020).

Uso (desde la carpeta del proyecto):
    .venv/bin/python scripts/mapa3_raster.py

Lee:     datos/per_ppp_2000_1km_Aggregated.tif, datos/per_ppp_2020_1km_Aggregated.tif
         datos/gadm41_PER_3.json (distritos)
Guarda:  datos/lima_ppp_2000_1km.tif, datos/lima_ppp_2020_1km.tif (rasters recortados)
         mapas/indicadores.csv
         mapas/mapa3_raster.png (200 dpi)

Departamento de Lima = los polígonos de GADM "Lima" (9 provincias) y "LimaProvince"
(Lima Metropolitana). No incluye el Callao.
"""

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from rasterio.mask import mask
from rasterio.transform import Affine
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
MAPAS = RAIZ / "mapas"
DISTRITOS = DATOS / "gadm41_PER_3.json"
ANIOS = [2000, 2020]
NOMBRES_GADM_LIMA = ["Lima", "LimaProvince"]
CRS_AREA = 32718  # UTM 18S, en metros, para calcular áreas
SUBDIVISION = 10  # cada píxel de ~1 km se divide en 10 x 10 celdas de ~100 m


def recortar(anio, limite):
    """Recorta el raster nacional al límite del departamento y lo guarda en datos/."""
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"lima_ppp_{anio}_1km.tif"
    with rasterio.open(origen) as src:
        datos, transform = mask(src, [limite], crop=True, all_touched=True)
        perfil = src.profile | {"height": datos.shape[1], "width": datos.shape[2],
                                "transform": transform}
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    return destino


def poblacion_por_distrito(ruta_raster, distritos):
    """Suma la población de cada distrito.

    Los distritos de Lima Metropolitana son pequeños (Lince mide 2.8 km²) frente a
    píxeles de ~0.85 km². Si se suman píxeles enteros, un píxel que cae entre dos
    distritos se asigna completo a uno solo. Para repartirlo mejor, se divide cada
    píxel en 10 x 10 celdas con 1/100 de su población (el total no cambia) y se
    suman las celdas cuyo centro cae dentro de cada distrito.
    """
    with rasterio.open(ruta_raster) as src:
        arr = src.read(1)
        nodata = src.nodata
        t = src.transform
    arr = np.where(arr == nodata, 0, arr).astype("float64")
    fino = np.kron(arr, np.ones((SUBDIVISION, SUBDIVISION))) / SUBDIVISION**2
    t_fino = t * Affine.scale(1 / SUBDIVISION)
    stats = zonal_stats(distritos, fino, affine=t_fino, stats="sum", nodata=-1)
    return [s["sum"] or 0.0 for s in stats], arr.sum()


def main():
    todos = gpd.read_file(DISTRITOS)
    distritos = todos[todos["NAME_1"].isin(NOMBRES_GADM_LIMA)].copy().reset_index(drop=True)
    limite = distritos.union_all()

    # 1. Recortar los rasters a Lima
    rasters = {anio: recortar(anio, limite) for anio in ANIOS}

    # 2. Población por distrito
    tabla = distritos[["GID_3", "NAME_2", "NAME_3"]].rename(
        columns={"GID_3": "id_gadm", "NAME_2": "provincia", "NAME_3": "distrito"})
    totales_raster = {}
    for anio, ruta in rasters.items():
        tabla[f"pob_{anio}"], totales_raster[anio] = poblacion_por_distrito(ruta, distritos)

    # 3. Indicadores
    tabla["area_km2"] = distritos.to_crs(CRS_AREA).area / 1e6
    tabla["cambio_pct"] = (tabla["pob_2020"] - tabla["pob_2000"]) / tabla["pob_2000"] * 100
    tabla["densidad_2000"] = tabla["pob_2000"] / tabla["area_km2"]
    tabla["densidad_2020"] = tabla["pob_2020"] / tabla["area_km2"]

    salida_csv = MAPAS / "indicadores.csv"
    MAPAS.mkdir(exist_ok=True)
    tabla.round({"pob_2000": 0, "pob_2020": 0, "area_km2": 2, "cambio_pct": 1,
                 "densidad_2000": 1, "densidad_2020": 1}).to_csv(
        salida_csv, index=False, encoding="utf-8")

    # 4. Mapa del cambio porcentual
    limites = [-100, -20, -5, 5, 20, 50, 1e9]
    etiquetas = ["Pierde más de 20 %", "Pierde 5 – 20 %", "Estable (±5 %)",
                 "Crece 5 – 20 %", "Crece 20 – 50 %", "Crece más de 50 %"]
    colores = ["#b2182b", "#ef8a62", "#f7f7f7", "#9ecae1", "#4292c6", "#08519c"]
    cmap = ListedColormap(colores)
    norm = BoundaryNorm(limites, cmap.N)

    mapa = distritos.join(tabla[["cambio_pct"]]).to_crs(CRS_AREA)
    provincias = mapa.dissolve(by="NAME_2")
    lima_metro = mapa[mapa["NAME_1"] == "LimaProvince"]

    fig, (ax, ax_zoom) = plt.subplots(1, 2, figsize=(13, 9),
                                      gridspec_kw={"width_ratios": [1.6, 1]})
    for eje, capa in [(ax, mapa), (ax_zoom, lima_metro)]:
        capa.plot(ax=eje, column="cambio_pct", cmap=cmap, norm=norm,
                  edgecolor="#999999", linewidth=0.25)
        eje.set_axis_off()
    provincias.boundary.plot(ax=ax, color="#333333", linewidth=0.7)
    lima_metro.dissolve().boundary.plot(ax=ax, color="black", linewidth=1.4)
    ax_zoom.set_title("Detalle: Lima Metropolitana (43 distritos)", fontsize=10, loc="left")

    ax.legend(handles=[Patch(facecolor=c, edgecolor="#999999", label=e)
                       for c, e in zip(colores, etiquetas)],
              title="Cambio de población\n2000 – 2020", loc="lower left",
              frameon=False, fontsize=9, title_fontsize=10)
    fig.suptitle("Cambio porcentual de la población por distrito, 2000 – 2020\n"
                 "Departamento de Lima", fontsize=14, fontweight="bold", x=0.02, ha="left")
    fig.text(0.02, 0.01,
             "Fuente: WorldPop, estimaciones de población a 1 km (ppp, 2000 y 2020). "
             "Límites distritales: GADM 4.1.\nNo incluye el Callao. Población sumada por "
             "distrito subdividiendo cada píxel en celdas de ~100 m.",
             fontsize=7.5, color="#555555", ha="left", va="bottom")

    salida_png = MAPAS / "mapa3_raster.png"
    fig.savefig(salida_png, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Resumen
    for anio in ANIOS:
        suma = tabla[f"pob_{anio}"].sum()
        print(f"Población {anio}: raster recortado {totales_raster[anio]:,.0f} | "
              f"suma de distritos {suma:,.0f}")
    print(f"Distritos: {len(tabla)}")
    print(f"Guardado: {rasters[2000].relative_to(RAIZ)}, {rasters[2020].relative_to(RAIZ)}")
    print(f"Guardado: {salida_csv.relative_to(RAIZ)}, {salida_png.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
