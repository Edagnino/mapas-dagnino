# Mapas: compromisos en espacios de diálogo y población en Lima

Este repositorio tiene un tablero interactivo y tres mapas, hechos con Python (geopandas, folium, rasterio y rasterstats). Usan dos fuentes:

- el registro de **compromisos abiertos en espacios de diálogo** del Estado peruano (junio 2026);
- las estimaciones de **población de WorldPop** para el departamento de Lima (2000 y 2020).

**Tablero en línea:** https://edagnino.github.io/mapas-dagnino/

## Qué hay en el repositorio

```
├── index.html                 Tablero interactivo (se publica con GitHub Pages)
├── mapas/
│   ├── mapa1_puntos.html      Mapa 1: un punto por compromiso (interactivo)
│   ├── mapa2_coropleta.png    Mapa 2: compromisos por departamento
│   ├── mapa3_raster.png       Mapa 3: cambio de población por distrito de Lima, 2000–2020
│   └── indicadores.csv        Tabla de población, cambio y densidad de los 171 distritos de Lima
├── scripts/
│   ├── descargar_datos.py     Descarga las fuentes a datos/ y descomprime los .zip
│   ├── mapa1_puntos.py        Genera el mapa 1
│   ├── mapa2_coropleta.py     Genera el mapa 2
│   ├── mapa3_raster.py        Recorta los rasters a Lima, calcula los indicadores y genera el mapa 3
│   └── tablero.py             Arma index.html
├── requirements.txt           Librerías de Python con sus versiones exactas
└── datos/                     (no se sube a GitHub: se crea con descargar_datos.py)
```

### El tablero (`index.html`)

Es una sola página con un título, cuatro cifras clave y cuatro mapas, uno debajo del otro. Todos los mapas tienen zoom y OpenStreetMap de fondo.

**Cifras clave:**
- 506 compromisos;
- 16 de 25 departamentos con al menos un compromiso;
- 141 compromisos en Apurímac;
- 11.5 millones de habitantes en Lima en 2020.

**Los cuatro mapas:**
1. **Compromisos:** un punto por compromiso. Al hacer clic se ven el caso, la región y el tipo de compromiso.
2. **Mapa de calor:** los mismos puntos, para ver dónde se concentran.
3. **Compromisos por departamento:** coropleta que muestra el dato al pasar el cursor.
4. **Departamento de Lima:**
   - la grilla de población de 2020 de WorldPop;
   - una capa que se prende y se apaga con el cambio de población 2000–2020 por distrito.

Para verlo hace falta conexión a internet, porque el fondo de OpenStreetMap y la librería de mapas se cargan en línea.

### Mapa 1: compromisos (`mapas/mapa1_puntos.html`)

Mapa interactivo con un punto por compromiso: 506 en total. Los puntos tienen color según el tipo: PIP (proyecto de inversión, 305) o Actividad (201). Los 506 compromisos caen en solo 61 lugares distintos, así que los puntos están agrupados y se separan al acercarse.

### Mapa 2: compromisos por departamento (`mapas/mapa2_coropleta.png`)

![Mapa 2](mapas/mapa2_coropleta.png)

El conteo usa la columna `REGIÓN` del CSV, no las coordenadas. Se unió a los límites de GADM nivel 1 comparando los nombres sin tildes ni espacios. Las 16 regiones del CSV encontraron pareja y entran los 506 compromisos.

El mapa tiene los **25 departamentos** del Perú: GADM trae Lima partida en dos polígonos y aquí se unieron en uno. Los 9 departamentos sin compromisos aparecen en gris.

### Mapa 3: cambio de población en Lima (`mapas/mapa3_raster.png`)

![Mapa 3](mapas/mapa3_raster.png)

Los rasters de WorldPop de 2000 y 2020 se recortaron al departamento de Lima, sin el Callao. Luego se sumó la población de cada uno de los 171 distritos.

Para que los distritos pequeños no pierdan ni ganen píxeles enteros en sus límites, cada píxel de ~1 km se dividió en 10 × 10 celdas de ~100 m, con la centésima parte de su población. El total no cambia.

La tabla `mapas/indicadores.csv` trae, por distrito:
- población 2000 y 2020;
- área en km²;
- cambio porcentual;
- densidad 2000 y 2020.

## Fuentes

Todos los archivos se descargaron el **2 de diciembre de 2026**.

| Dato | Fuente | Dirección |
|---|---|---|
| Compromisos en espacios de diálogo, junio 2026 | Plataforma Nacional de Datos Abiertos del Perú | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| Límites de departamentos (nivel 1) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| Límites de distritos (nivel 3) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| Población 2000, ~1 km | WorldPop, Global 2000–2020 (ppp, sin ajuste) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| Población 2020, ~1 km | WorldPop, Global 2000–2020 (ppp, sin ajuste) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |
| Mapa de fondo | © colaboradores de OpenStreetMap | https://www.openstreetmap.org/copyright |

## Errores y advertencias encontrados al verificar

### En el CSV de compromisos

1. **El archivo no está en UTF-8.** Viene en latin-1 y separado por punto y coma (`;`). Si se lee como UTF-8, falla en las tildes y la Ñ.
2. **29 latitudes no se pueden leer como número.** En las filas de Puno con ID 374 a 431, la latitud está escrita `?-14.8818`. El `?` está escrito así en el propio archivo; probablemente es un carácter especial que se perdió al exportar.
   - **Corrección aplicada:** se quitó el `?`. El punto cae entonces en Ayaviri, uno de los distritos que indica el registro.
3. **13 puntos caen fuera del Perú.** Son filas de Loreto, distrito Tigre (ID 13, 20, 24–33 y 47), con latitud `3.48972`. Es positiva, así que el punto cae en Colombia, a ~390 km del límite.
   - **Corrección aplicada:** se cambió el signo a `-3.48972`. Así el punto cae en el distrito Tigre.
4. **24 puntos caen dentro del Perú, pero en otra región.** No se corrigieron porque no hay una corrección obvia. Solo afectan a los mapas 1 y 2 del tablero (puntos y calor), porque el conteo por departamento usa la columna `REGIÓN`.
   - 20 de Ucayali caen en Junín, cerca del límite entre ambas regiones.
   - 3 de Puno caen en Áncash, a casi 700 km. Es claramente un error de la fuente.
   - 1 de Cusco cae en Arequipa.

### En GADM

5. **Los nombres vienen sin espacios** (`LaLibertad`, `SanJuandeLurigancho`). Para unir y para mostrar, se normalizaron.
6. **Lima viene partida en dos polígonos:** `LimaProvince` (Lima Metropolitana, 43 distritos) y `Lima` (las otras 9 provincias, 128 distritos). Por eso GADM trae 26 polígonos y no 25.
   - **Corrección aplicada:** en la coropleta y en el tablero se unieron en un solo departamento, así que el mapa tiene los 25 departamentos. El Callao queda aparte, como corresponde.
7. **Hay 4 nombres de distrito repetidos en Lima.** Por ejemplo, hay un Miraflores en Lima Metropolitana y otro en Huarochirí. La tabla de indicadores incluye la provincia y el código GADM (`id_gadm`) para distinguirlos.

### En WorldPop

8. **Las cifras no coinciden con las oficiales.** El producto *ppp* no está ajustado a los totales oficiales. Para Lima en 2020 da 11.5 millones de habitantes, frente a cerca de 10.6 millones que estima el INEI. Sirve para comparar distritos y ver tendencias, no como cifra oficial.
9. **Los cambios extremos están en distritos muy pequeños.** Por ejemplo, Laraos aparece con +511 %, pero pasa de 658 a 4,018 habitantes. Con tan poca población, pequeñas diferencias en el modelo producen porcentajes enormes.
10. **El raster recortado suma un poco más que los distritos.** El recorte conserva completos los píxeles del borde, incluidos los que caen sobre el Callao. Por eso suma más que los 171 distritos: unas 310 mil personas en 2020. Los indicadores usan la suma por distrito.

## Cómo reproducirlo

Se usó Python 3.9.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/descargar_datos.py
.venv/bin/python scripts/mapa1_puntos.py
.venv/bin/python scripts/mapa2_coropleta.py
.venv/bin/python scripts/mapa3_raster.py
.venv/bin/python scripts/tablero.py
```

`tablero.py` necesita que antes se haya ejecutado `mapa3_raster.py`, porque usa su tabla y el raster recortado de Lima.
