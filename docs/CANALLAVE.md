# Canallave: arena y Las Peñuescas

Fuentes: PNOA Máxima Actualidad (IGN / SCNE, CC BY 4.0, [servicio WMS](https://www.ign.es/wms-inspire/pnoa-ma)), OSM (playa 651758502) y [fotos y descripción de Canallave](https://www.turicantabria.com/playa-de-canallave/). Recorte norte arriba de 950 m, E 422225, N 4811580 (EPSG:25830). Las Peñuescas es un promontorio rocoso entre ambos arenales y no se debe borrar. La fase de marea de PNOA explica parte de su anchura distinta a la del juego.

Máscara dibujada para dar continuidad a la arena seca y distinguir la roca, sin añadir placas ni convertir las laderas altas en arena. Suavizado de la orilla en 1.642 vértices, hasta 1,12 m, con reserva de roca. No se cambia nivel del mar, pinar, accesos ni el estacionamiento. Cerca aún se ve la discretización de la malla de 5 m.

`python pipeline/pilots/playas_liencres.py canallave --geometry` reconstruye desde `e8c1ed5`. `PlayasLiencresSmokeTest.gd -- canallave` comprobó 11 casos: cotas, borde bajo, transecta seca, atlas, datum, F5 y streaming. `PlayasCapture.gd -- canallave` reproduce la cenital y las dos vistas a pie.
