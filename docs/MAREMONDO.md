# Maremondo / Complejo Rhin

Recreación exterior a escala de Plaza de Italia, 3B, en la Primera Playa del Sardinero. Referencia catastral `6838301VP3163H`, POI OSM `way/782476649`, chunk `c_32_14`, ancla del modelo `[1584, -1112]`. El casino, la carretera y el quiosco Regma no se modifican. Se retiran 361 caras del volumen genérico del restaurante; el catastro y los datos de POI se conservan.

La planta combina la huella catastral y la ortofoto. En el juego aparecen las fachadas acristaladas de los dos niveles, la cubierta plana, las terrazas, La Amura, la cubierta en abanico y dos escaleras con barandillas. La pintura de la torre es una interpretación propia: representa el efecto del color y los tubos de la obra de Roberto Orallo, sin copiarla. Las cotas, los muebles y la vegetación se han simplificado para el juego; no se modelan interiores. El acabado de arena se integra en el terreno nativo y no modifica ni su altura ni su colisión.

## Fuentes

- [Ortofoto PNOA del IGN, 110 m, norte arriba](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=436721,4813497,436831,4813607&WIDTH=990&HEIGHT=990). Imágenes comparativas atribuidas a IGN-PNOA, SCNE.
- [Colegio Oficial de Arquitectos de Cantabria: Complejo Rhin](https://patrimonio.coacan.es/complejo-rhin-santander/). Vistas desde playa, niveles y antecedentes de la torre.
- [Maremondo](https://www.restaurantemaremondo.com/), [La Amura](https://www.restaurantemaremondo.com/restaurante-amura/) y [La Boîte](https://www.restaurantemaremondo.com/restaurante-la-boite/). El [reportaje de la reforma de La Amura](https://www.eldiariomontanes.es/cantabria-mesa/maremondo-estrena-espacio-20200620203614-ntvo.html) confirma su configuración acristalada.
- [Google Maps](https://www.google.com/maps/place/Restaurante+Maremondo+Santander/@43.4722353,-3.7818097,17z/data=!3m1!4b1!4m6!3m5!1s0xd494b09abd1af27:0xc7520eb1c41983c9!8m2!3d43.4722353!4d-3.7818097!16s%2Fg%2F1tf76tz6) y Street View de julio de 2026 se usaron solo como referencias, no como texturas redistribuidas.

## Regenerar y comprobar

```sh
python pipeline/landmarks/maremondo.py
python pipeline/sync_game_assets.py
godot --headless --path game --editor --import
godot --headless --path game --fixed-fps 120 --script res://scripts/tests/MaremondoSmokeTest.gd
CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MaremondoCapture.gd -- maremondo
```

Usar `--trim` exclusivamente sobre el `buildings_mesh.bin` previo a esta modificación. Las pruebas comprueban la colisión de las cubiertas, los niveles y la continuidad de la escalera principal usando la cápsula del personaje y `move_and_slide` en subida y bajada. No se simulan el teclado ni la entrada de cámara.
