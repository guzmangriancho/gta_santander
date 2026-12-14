# Chiringuito El Puntal Tricio

Primer chiringuito desde el extremo de El Puntal. La [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma) y [OSM](https://www.openstreetmap.org/way/230830044) fijan la planta, la posición del techo claro y los parasoles de la orilla. Las mesas de tabla, asientos de tronco y parasoles escalonados siguen las [fotografías de Tapas](https://www.tapasmagazine.es/asi-es-el-puntal-somo-cantabria-uno-de-los-best-chiringuitos-2023/). La caseta, el mobiliario exterior y el rótulo se han modelado sin usar las fotos como textura. No incluye interior de servicio ni modifica el embarcadero, la playa o las dunas.

El modelo sustituye solo la extrusión de Catastro `000411700VP41A`; conserva el punto de interés. El generador comprueba que todos los triángulos retirados pertenecen a esa única huella. La terraza y sus peldaños enlazan con la arena original y se puede caminar bajo el toldo.

Regenerar: `python pipeline/landmarks/puntal_tricio.py`, `python pipeline/sync_game_assets.py --mode link`. Prueba: `godot --headless --path game --script res://scripts/tests/PuntalTricioSmokeTest.gd`.
