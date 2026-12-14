# Chiringuito El Capricho

Segundo chiringuito de El Puntal. La planta y la cubierta se orientan con [PNOA](https://www.ign.es/wms-inspire/pnoa-ma) y [OSM](https://www.openstreetmap.org/way/230830045); las [fotografías de fachada](https://wanderlog.com/es/place/details/9814275/chiringuito-el-capricho) muestran la caseta blanca con franja azul, los toldos azules del mostrador, la terraza lateral bajo un techo claro y el mástil de la entrada. Geometría y rótulo modelados para el juego, sin usar las fotos como texturas. No se recrea la cocina ni se alteran la arena, las dunas o el agua.

El Catastro del sector no contiene un edificio allí. Se conserva el punto de interés existente; la nueva caseta, la terraza lateral y los peldaños usan una malla de colisión propia.

Regenerar: `python pipeline/landmarks/puntal_capricho.py`, `python pipeline/sync_game_assets.py --mode link`. Prueba: `godot --headless --path game --script res://scripts/tests/PuntalCaprichoSmokeTest.gd`.
