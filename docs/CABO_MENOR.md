# Cabo Menor y su mirador

## Fuentes y escala

- [PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), IGN / SCNE, CC BY 4.0. Recorte norte arriba de 190 × 190 m, `436747,4814915,436937,4815105` (EPSG:25830); se trazaron plataforma y afloramientos, no sombras ni posición de la marea. El recorte no se usa como textura.
- [Google Maps, satélite](https://www.google.com/maps/@43.486220,-3.781806,18z/data=!3m1!1e3) confirma el mirador en el giro junto al límite del golf. El acceso principal llega por el oeste y continúa hacia el este por el sendero natural. Ancla XZ `1590,-2623`, objeto en `c_32_17`, estratos sobre `c_32_17` y `c_32_16`. Se conservan [OSM 1029702169](https://www.openstreetmap.org/way/1029702169), el ramal `1029702170` y los enlaces existentes `820464423` y `530977624`.
- Las fotos archivadas de [Camino Cabo Menor III](https://playacostacan.blogspot.com/2010/06/camino-cabo-menor-iii.html) (30/06/2010) y [IV](https://playacostacan.blogspot.com/2010/06/camino-cabo-menor-playa-de-matalenas.html) (01/07/2010) muestran desde la punta y desde el mirador la roca estratificada, el giro del paseo, el tablado y la barandilla. [Entre Cabos](https://elecoturista.com/experiencias/entre-cabos-ruta-geologica-por-la-costa-quebrada-de-santander/) describe los estratos y pliegues claros. Cotas de la tarima, postes y cartel adaptadas al mapa, no medidas in situ. No se reconstruye el panel informativo exacto.

## Construcción

El tablado termina en la huella GTAP real, sin superponerse al pavimento. La primera aproximación dejaba un salto de unos 0,7 m donde el camino oeste entraba en la tarima. Se eliminaron los solapes y se ajustaron las cotas en ambos bordes nativos, limitando la pendiente fuera de ellos y dejando un resalto de 2,2 cm en el encuentro. Se conservaron los dos enlaces sin cambiar el controlador ni el terreno. La tarima, la barandilla y el soporte del cartel tienen colisión; el acabado de roca no. Se reutilizan las fuentes canónicas de tarima y piedra; la veta de los estratos es procedural con semilla fija. El acabado de roca sigue los triángulos del relieve existente y se separa del camino; no cambia alturas, agua ni contorno costero. No se modelaron el muro perimetral completo, el golf, los restos de la batería ni las plataformas que son agua en el mapa base. Al borde del recorte sigue notándose el cambio de material con la costa de base.

## Pruebas

```sh
python pipeline/landmarks/cabo_menor.py
python pipeline/sync_game_assets.py
godot --headless --path game --editor --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CaboMenorSmokeTest.gd
CAPTURE_DIR=/tmp/cabo godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CaboMenorCapture.gd -- final normal
CAPTURE_DIR=/tmp/cabo godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CaboMenorCapture.gd -- base control
```

Quince comprobaciones de Godot: paso entre los dos ramales del mirador y senda natural, ambos sentidos sin salto; instancias, rayos de colisión e IDs, F1, F5 y descarga/recarga por streaming. Cinco cámaras fijas, incluida cenital y ambas entradas a la tarima. No se midió rendimiento.
