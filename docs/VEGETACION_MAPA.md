# Vegetación automática: revisión de masas arbóreas

La pasada busca coincidencia entre alturas de vegetación del PNOA-LiDAR y señal verde de la ortofoto PNOA. Solo se recupera sombra dentro de agrupaciones con altura y señal verde próximas. Se excluyen calzadas, caminos, edificios, pavimento, arena, costa, aeródromo, zonas de autor y árboles colocados. No se modifica el terreno ni se añaden colisiones. Las formas genéricas son una representación de cubiertas y alturas aproximadas; no son pies inventariados ni identifican especies. No se generan tojos, setos bajos ni praderas automáticamente con este dato.

## Fuente y fechas

Obra derivada de PNOA-LiDAR MDSnV2,5 primera cobertura, IGN / SCNE, CC BY 4.0. [Producto](https://centrodedescargas.cnig.es/CentroDescargas/modelo-digital-superficies-vegetacion-mdsnv2_5-primera-cobertura), [vuelo de Cantabria en 2012](https://pnoa.ign.es/pnoa-lidar/primera-cobertura) y [servicio de cobertura](https://wcs-mds.idee.es/mds?SERVICE=WCS&VERSION=2.0.1&REQUEST=DescribeCoverage&COVERAGEID=mdsn_v025). Normaliza interpolando alturas relativas de clases 3, 4 y 5. Un cero no prueba ausencia de árboles. La ortofoto PNOA Máxima Actualidad, calles de OpenStreetMap © colaboradores, ODbL, y datos de Catastro se documentan en `datos_reales/manifest.json`. La ortofoto de referencia está comprimida y no permite confirmar una copa individual. Los cambios tras 2012, árboles en sombra y explanadas con señal ambigua pueden quedar sin representar. No se usaron descargas regionales con limitaciones comerciales.

Para recuperar los tres originales se admite `GetCoverage` WCS 2.0.1, cobertura `mdsn_v025`, `FORMAT=image/tiff`, `SUBSET=y(4806500,4816500)` y respectivamente `SUBSET=x(420500,428000)`, `SUBSET=x(428000,435500)`, `SUBSET=x(435500,442500)`. Son recortes de resolución nominal 2,5 m en EPSG:3042. No usar composiciones en JPEG ni el servicio de superficies de edificios. La pasada reproyecta las tres ventanas directamente a la cuadrícula EPSG:25830 de 2,5 m y registra su huella SHA-256.

```
python pipeline/pilots/vegetacion_mapa.py /tmp/cubiertas veg-0.tif veg-1.tif veg-2.tif
python pipeline/pilots/install_vegetacion_mapa.py /tmp/cubiertas
```

La primera orden deja `canopy-coverage.json`, superposiciones de control y una página binaria por celda. La segunda es explícita y sustituye las páginas generadas en las celdas jugables; no toca ninguna colocación de autor. Cada página GTAV contiene seis flotantes por anclaje: X local, Y de terreno cercano, Z local, altura de copa, densidad y Y de terreno intermedio. Cada chunk carga hasta cuatro lotes `MultiMesh`; al cambiar el detalle mueve solo la altura de apoyo a los triángulos correspondientes, con una diferencia máxima admitida de 0,65 m antes del redondeo. Los lotes se descargan junto con sus celdas. El terreno de vista general que queda fuera del streaming no lleva árboles de esta pasada.

## Cobertura calculada, no inventario

De las 429 celdas jugables, 329 tienen anclajes, 79 tienen terreno por encima del umbral pero sin candidato que pase todos los filtros, y 21 no tienen muestras de tierra por encima de 2,6 m. No faltan píxeles del ráster de altura en el dominio terrestre evaluado; no es prueba de datos actuales o suficientes en cada celda. El conjunto de revisión contiene 20.321 anclajes de representación, y no 20.321 árboles medidos. Dos ejecuciones produjeron las mismas 329 páginas binarias. `VegetacionMapaSmokeTest.gd` comprueba transición de triángulos, posición, lotes, recarga y streaming, usando un renderer gráfico para leer las transformaciones reales del MultiMesh.
