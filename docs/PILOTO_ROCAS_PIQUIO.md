# Lajas de roca en la punta de Piquío

Siete afloramientos bajos en dos grupos al pie de la punta. No se cambian alturas de terreno, agua, jardines, paseo ni mobiliario. Se reutilizan tres modelos facetados de 40–46 triángulos con una paleta caliza apagada y toques de musgo. El sistema de zonas los instancia por modelo y monta colisionadores propios en capa 4. La ladera alta original no se remodela.

Referencias: [ortofotos PNOA del IGN](https://www.ign.es/wms-inspire/pnoa-ma) de Piquío, Mataleñas y La Magdalena; [guía Geolodía de Costa Quebrada](https://sge.usal.es/archivos_pdf/geolodia21/guias_geolodia21/gdia21guia_cantabria.pdf) para fracturas, bancos y bloques al pie de los afloramientos; modelos `cq_relleno_losa_tabular_quebrada` y `cq_relleno_caliza_con_costra` del catálogo para mantener el estilo. La orientación es una aproximación visual, no un levantamiento geológico. No se incorporan fotografías al repositorio.

- Regenerar: `python pipeline/pilots/rocas_piquio.py` con NumPy, SciPy, Pillow y Shapely, sobre el terreno y el atlas del piloto. Se comprueba la huella con las piezas curadas y el pavimento; las cotas de apoyo se calculan a partir de las caras trianguladas originales. No se modifica el generador regional.
- Comparar: `CoastMaterialPilotCapture.gd -- piq-rock`, con la zona `sardinero/rocas_piloto` desactivada y activada. La cámara y la máscara de materiales se mantienen.
- Validar: `PiquioRockPilotSmokeTest.gd` comprueba el impacto de rayos sobre las siete rocas y la descarga y recarga de la zona; la batería de siete pruebas costeras conserva cero fallos.

## Segunda pasada: estratos en la cara

Se mantienen las siete lajas caídas. Una malla de 2.534 triángulos se encaja en la cara bajo el muro del mirador, con bancos interrumpidos y hasta 1,14 m de relieve sobre el terreno existente. No se cambia la cuadrícula base ni la cota del agua. El modelo y su colisión se cargan con la misma zona. La huella queda a 2,56 m o más del pavimento nativo y a 3,20 m o más del centro del mobiliario de playa; se ve la franja reservada al banco y a la farola. La unión con la malla original sigue siendo visible en el borde derecho desde cerca.

- Regenerar en orden: `python pipeline/pilots/rocas_piquio.py && python pipeline/pilots/rocas_piquio_pared.py`.
- Comparar con la misma cámara del piloto: desactivar solo el objeto `roca_piloto_piquio_estratos` para el antes; mantener la zona y las siete lajas activas.
- Validación de motor: siete rayos en lajas, cuatro en estratos, descarga, recarga y recarga de zona sin duplicados; siete pruebas de regresión con cero fallos.

## Tercera pasada: derrumbe al pie

Se sustituyen las siete lajas planas por siete fragmentos angulosos en dos grupos, tres modelos de 64 triángulos. La pared v2 conserva sus dos GLB intactos. Cada fragmento queda enterrado por la base y lleva una malla de colisión igual a la visible. Sobresalen 0,72–2,65 m; la huella más cercana sigue a 16,86 m del pavimento nativo y a 3,42 m de los centros del mobiliario. La comparación usa las dos cámaras de v2, sin cambiar sus materiales ni la iluminación. Misma regeneración en dos pasos y ocho pruebas sin fallos.
