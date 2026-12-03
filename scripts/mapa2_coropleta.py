"""Mapa coroplético: número de compromisos por departamento.

Uso (desde la carpeta del proyecto):
    .venv/bin/python scripts/mapa2_coropleta.py

Lee:     datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv
         datos/gadm41_PER_1.json
Guarda:  mapas/mapa2_coropleta.png (200 dpi)

El conteo usa la columna REGIÓN del CSV, no las coordenadas, así que
los errores de coordenadas no afectan este mapa.
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
GADM = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

# Clases del mapa: (mínimo, máximo, etiqueta)
CLASES = [(1, 5, "1 – 5"), (6, 15, "6 – 15"), (16, 30, "16 – 30"),
          (31, 60, "31 – 60"), (61, 10_000, "61 o más")]
COLORES = ["#fee5d9", "#fcae91", "#fb6a4a", "#de2d26", "#a50f15"]
GRIS = "#d9d9d9"


def clave(nombre):
    """Normaliza un nombre para unir: sin tildes, sin espacios, en mayúsculas.
    Así 'HUÁNUCO' (CSV) coincide con 'Huánuco' y 'LA LIBERTAD' con 'LaLibertad' (GADM)."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return sin_tildes.upper().replace(" ", "")


def cargar_departamentos():
    """Los 25 departamentos del Perú a partir de GADM nivel 1.

    GADM trae 26 polígonos porque parte Lima en dos: 'LimaProvince' (Lima
    Metropolitana) y 'Lima' (las otras 9 provincias). Aquí se unen en un solo
    departamento 'Lima'. El Callao queda aparte, como corresponde.
    """
    deptos = gpd.read_file(GADM)[["NAME_1", "geometry"]]
    deptos["NAME_1"] = deptos["NAME_1"].replace({"LimaProvince": "Lima"})
    deptos = deptos.dissolve(by="NAME_1", as_index=False)
    if len(deptos) != 25:
        raise ValueError(f"Se esperaban 25 departamentos y hay {len(deptos)}")
    return deptos


def clase_de(n):
    for i, (minimo, maximo, _) in enumerate(CLASES):
        if minimo <= n <= maximo:
            return i
    return None


def main():
    # 1. Contar compromisos por departamento
    df = pd.read_csv(CSV, encoding="latin-1", sep=";")
    conteo = df.groupby("REGIÓN").size().rename("compromisos").reset_index()
    conteo["clave"] = conteo["REGIÓN"].map(clave)

    # 2. Unir a los límites de GADM nivel 1 (25 departamentos, con Lima unida)
    deptos = cargar_departamentos()
    deptos["clave"] = deptos["NAME_1"].map(clave)
    deptos = deptos.merge(conteo[["clave", "compromisos"]], on="clave", how="left")

    sin_unir = set(conteo["clave"]) - set(deptos["clave"])
    if sin_unir:
        raise ValueError(f"Regiones del CSV que no se encontraron en GADM: {sin_unir}")

    # Proyección UTM 18S para que el Perú no se vea deformado
    deptos = deptos.to_crs(32718)
    con_datos = deptos[deptos["compromisos"].notna()].copy()
    sin_datos = deptos[deptos["compromisos"].isna()]
    con_datos["color"] = [COLORES[clase_de(n)] for n in con_datos["compromisos"]]

    # 3. Dibujar
    fig, ax = plt.subplots(figsize=(8, 10))
    sin_datos.plot(ax=ax, color=GRIS, edgecolor="white", linewidth=0.6)
    con_datos.plot(ax=ax, color=con_datos["color"], edgecolor="white", linewidth=0.6)

    # Número de compromisos sobre cada departamento con datos
    for _, fila in con_datos.iterrows():
        punto = fila.geometry.representative_point()
        n = int(fila["compromisos"])
        ax.annotate(str(n), (punto.x, punto.y), ha="center", va="center", fontsize=8,
                    fontweight="bold", color="white" if n > 30 else "#333333")

    leyenda = [Patch(facecolor=c, edgecolor="none", label=etq)
               for c, (_, _, etq) in zip(COLORES, CLASES)]
    leyenda.append(Patch(facecolor=GRIS, edgecolor="none", label="Sin datos"))
    ax.legend(handles=leyenda, title="Número de compromisos", loc="lower left",
              frameon=False, fontsize=9, title_fontsize=10)

    ax.set_title("Compromisos en espacios de diálogo por departamento\nPerú, junio 2026",
                 fontsize=14, fontweight="bold", loc="left")
    fig.text(0.02, 0.02,
             "Fuente: Compromisos Abiertos en Espacios de Diálogo, junio 2026 "
             "(Plataforma Nacional de Datos Abiertos).\n"
             "Límites: GADM 4.1. Departamentos según la columna REGIÓN del registro.",
             fontsize=7.5, color="#555555", ha="left", va="bottom")
    ax.set_axis_off()

    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Resumen
    print(f"Compromisos contados:        {int(con_datos['compromisos'].sum())} de {len(df)}")
    print(f"Departamentos en el mapa:    {len(deptos)}")
    print(f"Departamentos con datos:     {len(con_datos)}")
    print(f"Departamentos sin datos:     {len(sin_datos)} ({', '.join(sorted(sin_datos['NAME_1']))})")
    print(f"Mapa guardado en:            {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
