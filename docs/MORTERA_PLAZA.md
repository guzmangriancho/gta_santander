# Plaza de los Condes de la Mortera

Se reconstruye el paseo y sus aparcamientos delante de la iglesia de Mortera, en `c_08_08`. La isla pavimentada tiene remates redondeados, plantación central, paso de peatones y plazas a ambos lados. Dos bancos de madera y metal observados sustituyen los antiguos bancos de piedra del recinto de la iglesia. Se mueve el monolito al extremo junto a la iglesia y se añaden farolas dobles, hidrante y señales. Se conservan la iglesia, el terreno y el grafo viario; se ajusta la rasante de la capa local para salvar la acera del modelo anterior. No se rehacen las casas. El mobiliario es una interpretación del material visible, no un inventario en campo: en algunos ángulos los coches y los árboles tapan parte del paseo.

## Referencias

- [Ortofoto PNOA, IGN/SCNE, 210 × 150 m, norte arriba](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=424625,4810590,424835,4810740&WIDTH=1470&HEIGHT=1050).
- [Monolito y plaza, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Plaza_de_los_Condes_de_la_Mortera_y_Monolito.JPG) y [acuerdo de denominación](https://condadodelamortera.blogspot.com/2013/07/plaza-de-los-condes-de-la-mortera_10.html).
- Satélite de Google Maps y vistas de calle de agosto de 2026 y septiembre de 2009, usados solo como referencia. La toma de 2009 despeja parte del cruce central, pero no confirma el inventario actual. Sin imágenes de calle redistribuidas en el juego.

## Regeneración y prueba

```sh
python pipeline/landmarks/mortera_plaza_condes.py
python pipeline/sync_game_assets.py --mode link
godot --headless --editor --path game --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MorteraPlazaSmokeTest.gd
CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MorteraPlazaCapture.gd -- mortera
```
