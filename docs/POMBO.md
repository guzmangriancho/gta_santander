# Plaza de Pombo, Santander

Zona `centro/pombo`, entre `c_29_11` y `c_29_12`. El quiosco octogonal abierto se apoya en un zócalo de piedra, con estructura azul, barandilla, cubierta oscura y remate. La escalera tiene cinco huellas visibles; el jugador sube por una rampa continua. Se sustituyen 84 triángulos de los volúmenes catastrales del quiosco y de dos accesos al aparcamiento (`5227302VP3152E` y `5227301VP3152E`). Las casetas usan cristal simulado y no abren al subsuelo.

El pavimento de cuadrados grises con juntas claras sigue las cotas del terreno de la plaza. La nueva superficie une los tramos de acera que dejaban el centro en césped; nivela el enlace peatonal al norte hacia Cañadío y permite atravesar el brazo oeste hacia el Mercado del Este. Se conservan las calzadas y rampas del aparcamiento. Bancos azules, alineaciones de árboles, farolas, papeleras y terrazas reproducen la distribución general, sin pretender un inventario exacto. Se recrea la plaza abierta vista en agosto de 2025, no los cierres posteriores. Casa Pombo, el Club de Regatas y el mercado quedan fuera de este cambio.

Referencias: [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=435020,4812390,435200,4812570&WIDTH=900&HEIGHT=900) (CC BY 4.0, recorte norte-arriba de 180 × 180 m), [Google Maps satélite](https://www.google.com/maps/@43.46255,-3.80212,180m/data=!3m1!1e3) y Street View de agosto de 2025 (desde la plaza) y septiembre de 2019 (Ataúlfo Argenta, `11Uvyodq0rF6CQCsLsYJUw`). Google solo se usó como referencia.

```sh
python pipeline/landmarks/pombo.py # --trim-native solo con el GTAB original
python pipeline/sync_game_assets.py --mode link
godot --headless --editor --path game --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PomboSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PomboCapture.gd -- pombo
```

La prueba de humo verifica los 77 objetos de la intervención contando ambos chunks, la altura del quiosco, el ascenso sin salto con el controlador de peatón, el paso sur, el brazo oeste y 42 m por el acceso norte. También descarga y recarga el chunk sin duplicar el quiosco.

La revisión del arbolado elimina las dos alineaciones meridionales superpuestas. Las 29 posiciones aproximadas se toman de las copas de la ortofoto norte-arriba, separando los dos tramos del paseo sur y conservando el claro central. Allí donde la copa tapa el tronco no se afirma una posición topográfica ni un recuento exacto. El resto de las 48 piezas no cambia.
