# Cantil de Paseo Pereda

Segunda fase, desde el enlace con Calderón (X=26) hasta el acceso al Club Marítimo (X=323,71). Los 304 m de cantil reproducen el quiebro del paseo junto a Los Raqueros. Hay una sola superficie transitable en el paseo nuevo; los materiales distinguen solado, sillería, remate y zócalo. Los bronces, la pasarela del club, la dársena de Molnedo y el pequeño acceso inferior al agua quedan fuera de este commit.

Medidas: [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma), EPSG:25830 BBOX `435210,4812365,435538,4812455`, [imagen satelital del mismo tramo](https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox=435210,4812365,435538,4812455&bboxSR=25830&imageSR=25830&size=1640,450&format=jpg&f=image), y costa OSM 100542115. [Fotos desde tierra y desde la bahía](https://tufotodesantanderengrande.es/cantabria/fotos-real-club-maritimo-santander-rcms/) para distinguir el borde superior de su pie mojado y dejar abierta la plaza. Los materiales proceden de la biblioteca del juego. La cota es de juego, no un levantamiento.

El perfil enlaza con Calderón en X=26 y cruza la junta de los chunks `c_29_11` y `c_30_11` en X=308. La misma planta recorta visual y físicamente el talud falso, bajo el nuevo solado y del lado del agua. El GTAT y el mapa de cotas permanecen intactos; el detalle cerca de la cámara usa GTCT. Se mantienen calzada, marcas y aceras fuera de la zona de sustitución. Se retiran las caras GTAR/GTAP y el recubrimiento visual anterior solo en el área sustituida. Los noráis, farolas y palmeras afectados se recolocan con cota explícita; los elementos al oeste se mantienen. No cambia el MDE del mapa lejano.

```sh
python pipeline/landmarks/pereda_cantil.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PeredaCantilSmokeTest.gd
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MuelleCalderonSmokeTest.gd
godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/RoadTunnelSmokeTest.gd -- centro_botin
CAPTURE_DIR=/tmp/port godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PeredaCantilCapture.gd -- final normal
```

Verificación con un peatón: tramo entero y enlace con la calle en ambos sentidos; el control antes del cambio se atascaba en ambos sentidos al llegar a la zona de Los Raqueros. Rayos por ambos lados de la junta, colisión del muro desde la bahía, ausencia de terreno sobre el agua, 49 colocaciones de mobiliario sobre el nuevo solado, F1, F5 y descarga/recarga. El túnel del Centro Botín conserva sus rampas y su recorrido en ambos sentidos.
