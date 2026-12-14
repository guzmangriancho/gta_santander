# Monumento a las víctimas del Cabo Machichaco

Recrea el memorial frente a la Estación Marítima como pieza independiente, sin rehacer el puerto ni la plaza. La plataforma circular de piedra (~8,3 m), la senda corta de acceso desde el suroeste, los tres peldaños, el pedestal con la fecha «3 · NOV · 1893», el grupo de bronce (silueta simplificada) y el remate escalonado y acanalado siguen las fotografías de 2025 y la ortofoto PNOA. No se toca ningún binario del mundo: la zona es enteramente aditiva y se apoya sobre la superficie nativa; el césped, los paseos, la calzada y la Estación Marítima quedan como estaban.

- Fotografías del monumento y su acceso: https://www.santanderquehacer.com/monumento-cabo-machichaco/
- Identificación del memorial frente a la Estación Marítima: https://www.santander.es/ayuntamiento/gobierno-municipal/agenda-institucional/conmemoracion-del-129-aniversario-del-cabo
- Distinción respecto al Monumento al Incendio: https://turismo.santander.es/que-hacer/paseos-por-santander/santander-la-marinera
- PNOA, ortofoto IGN de la plataforma: https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=434590%2C4812075%2C434735%2C4812210&WIDTH=1160&HEIGHT=1080&FORMAT=image%2Fpng

`python pipeline/landmarks/machichaco.py` genera la zona y los dos GLB sobre la base `83a1e51`. La placa con la fecha es una textura generada con el rótulo, no geometría. `godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MachichacoSmokeTest.gd` prueba colisión del pedestal, plataforma y senda, terreno conservado alrededor, tres recorridos a pie en ambos sentidos y recarga sin duplicados. `MachichacoCapture.gd` compone el antes desde el mundo y zonas de la base con las mismas cámaras.
