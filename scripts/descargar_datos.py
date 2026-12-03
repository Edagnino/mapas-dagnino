"""Descarga los datos del proyecto a la carpeta datos/ y descomprime los .zip.

Uso (desde la carpeta del proyecto):
    .venv/bin/python scripts/descargar_datos.py

Si un archivo ya existe, no se vuelve a descargar.
"""

import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "datos"

URLS = [
    # Compromisos en espacios de diálogo (Datos Abiertos Perú)
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    # Límites administrativos GADM 4.1: departamentos (nivel 1) y distritos (nivel 3)
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    # Población WorldPop 1 km, años 2000 y 2020
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]


def tamano_legible(n_bytes):
    for unidad in ["B", "KB", "MB", "GB"]:
        if n_bytes < 1024 or unidad == "GB":
            return f"{n_bytes:.1f} {unidad}"
        n_bytes /= 1024


def descargar(url):
    nombre = unquote(Path(urlparse(url).path).name)
    destino = CARPETA_DATOS / nombre
    if destino.exists():
        print(f"Ya existe, se omite: {nombre}")
        return destino

    print(f"Descargando {nombre} ...")
    temporal = destino.with_suffix(destino.suffix + ".parcial")
    with requests.get(url, stream=True, timeout=60,
                      headers={"User-Agent": "descargar-datos/1.0"}) as r:
        r.raise_for_status()
        with open(temporal, "wb") as f:
            for bloque in r.iter_content(chunk_size=1024 * 1024):
                f.write(bloque)
    temporal.rename(destino)
    return destino


def descomprimir(ruta_zip):
    with zipfile.ZipFile(ruta_zip) as z:
        z.extractall(CARPETA_DATOS)
        return z.namelist()


def main():
    CARPETA_DATOS.mkdir(exist_ok=True)
    fallos = []

    for url in URLS:
        try:
            ruta = descargar(url)
            print(f"  OK  {ruta.name}  ({tamano_legible(ruta.stat().st_size)})")
            if ruta.suffix == ".zip":
                for nombre in descomprimir(ruta):
                    extraido = CARPETA_DATOS / nombre
                    print(f"      descomprimido: {nombre}  ({tamano_legible(extraido.stat().st_size)})")
        except Exception as e:
            print(f"  ERROR  {url}\n         {type(e).__name__}: {e}")
            fallos.append(url)

    print()
    if fallos:
        print(f"{len(fallos)} archivo(s) no se pudieron descargar:")
        for url in fallos:
            print(f"  - {url}")
        sys.exit(1)
    print("Todos los archivos se descargaron correctamente.")


if __name__ == "__main__":
    main()
