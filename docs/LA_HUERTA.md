# La Huerta, Soto de la Marina

Calle de la Arnía 1, Santa Cruz de Bezana. Catastro devuelve 1(B) para la parcela `6729037VP2162N`, al oeste de la calle. La pieza sigue el límite oficial. Se reconstruye solo el volumen catastral propio, el jardín con bancales y árboles, el pabellón, y el patio bajo toldo con frente de piedra, carpintería oscura y parra. Los edificios fuera de parcela, incluida la franja de cubierta al sur, conservan sus mallas y texturas originales. No hay interior, coches ni tráfico y no se cambia el trazado de la calle ni su acera.

- [Catastro, parcela 6729037VP2162N](https://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx?service=WFS&version=2.0.0&request=GetFeature&STOREDQUERY_ID=GetParcel&refcat=6729037VP2162N&srsname=EPSG%3A25830), contorno vectorial en ETRS89 / UTM 30N. [Consulta por coordenadas de Catastro](https://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/OVCCoordenadas.asmx/Consulta_RCCOOR?SRS=EPSG%3A25830&Coordenada_X=426669.3&Coordenada_Y=4812679.9) enlaza dirección y referencia.
- [IGN/SCNE, PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=426621%2C4812634%2C426716%2C4812729&WIDTH=950&HEIGHT=950&FORMAT=image%2Fpng), CC BY 4.0, recorte norte-arriba de 95 × 95 m. Se contrastan la calle, el pabellón, las cubiertas del recinto y la posición de varias sombrillas. El marcador alternativo de un directorio queda al noroeste fuera de parcela.
- [El Diario Alerta, julio de 2025](https://www.eldiarioalerta.com/articulo/bezana/comer-jardin-cantabria-existe-contamos-donde/20250726213520567183.html), describe jardín con frutales, enredaderas y terraza. [TodoBares, ficha y foto del patio](https://www.todobares.com/bar/lahuerta-santacruzdebezana/) permite comprobar el porche, las hojas, toldo, piedra y pavimento. Son referencias, no texturas del juego. Las alturas y el mobiliario no se han medido en campo.

En `c_12_12` se retiran 27 triángulos del GTAB de este volumen. Se mantienen GTAP, carretera, terreno y vegetación nativa. Los acabados del jardín se ajustan al firme y se cortan contra la calzada. La estructura y el firme tienen colisiones separadas.

```sh
PYTHONPATH=.:pipeline/landmarks python pipeline/landmarks/la_huerta.py
godot --headless --path game --editor --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LaHuertaSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/LaHuertaCapture.gd -- despues normal
```

Los controles incluyen dos recorridos con el peatón, ambos en ida y vuelta: acera a terraza (7 hitos) y camino entre pabellón y huerto (6 hitos). También se comprueban tres puntos despejados de calzada, colisiones e IDs del muro y del firme, F1, F5 y descarga/recarga.
