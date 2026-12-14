# La Frontera, Cueto

Bar de la calle de Jorge Sepúlveda 9, Santander. Chunk `c_27_14`. La planta del pub sigue la parte construida de `4439203VP3143G`; el tramo norte de cubierta ligera recorre la parte no edificada del mismo registro. Al oeste se han recreado las losas, el toldo rojo, la ventana exterior y la puerta elevada con escalones; al sur quedan el jardín, la palmera y las mesas con parasol. La carpintería exterior que no se distingue en las fotos no se ha recreado; no hay interior ni acceso al bar. El jardín incorpora ahora los cierres visibles en las fotos: el seto recortado continuo del borde oeste, el seto junto a la escalera, el murete sur con su portón y el retorno vegetal al norte que esconde las mesas al mirar desde la calle Jorge Sepúlveda. Este último no es el seto de la escalera: termina antes del corredor de entrada, que queda libre. La cota de coronación se aproxima a partir de las fotos; la ortofoto fija su posición en planta. El pavimento del jardín se apoya sobre el firme del mapa con un acabado local; calzada, cruce pintado y acera siguen siendo los mismos binarios.

Fuentes: [OpenStreetMap, elemento 986966347](https://www.openstreetmap.org/way/986966347); referencia catastral y geometría de `buildings_and_pois.json`; [IGN/SCNE PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG:25830&BBOX=434325,4813750,434410,4813835&WIDTH=850&HEIGHT=850&FORMAT=image/png), CC BY 4.0, recorte norte-arriba de 85 × 85 m; [Comer en Santander, terraza y jardín](https://www.comerensantander.com/local/la-frontera/); [foto Panoramax identificada en OSM, julio de 2026](https://panoramax.mapcomplete.org/derivatives/52/cb/9d/f5/d23e-403e-a7b1-16251320be08/sd.jpg). Las fotos no son materiales del juego.

El generador retira los 23 triángulos del volumen sustituido y una sola instancia genérica de copa en la posición donde la ortofoto muestra la palmera. Conserva los vértices originales de GTAB y los otros 43 registros de vegetación de la tesela. La cobertura del jardín se corta contra la calzada y las marcas, y sus acabados se apoyan en GTAP sin borrar ninguno de sus triángulos. La zona tiene colisiones separadas de estructura y jardín.

```sh
PYTHONPATH=.:pipeline/landmarks python pipeline/landmarks/la_frontera.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LaFronteraSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/LaFronteraCapture.gd -- nuevo normal
```

La prueba marcha con el controlador del peatón en ambos sentidos desde la acera por el patio hasta los peldaños, y atraviesa el jardín en ambos sentidos. Comprueba también tres puntos en las calzadas nativas, ID y colisión, F1/F5 y descarga/recarga de la tesela.
