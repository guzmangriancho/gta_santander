# El Pescador: borde rocoso de la cala

Fuentes: ortofoto PNOA (IGN-SCNE CC BY 4.0, `datos_reales/comun/ortofoto_ref_continuo.tif`),
MDT05 (`mdt05_continuo.tif`), poligono oficial OSM `natural=beach` way 730122052 (ODbL).
Datum: marco 700 m con origen (-3200,-2180), u=x+3200, v=z+2180 (`/tmp/playas/maruca-pnoa.jpg`).

El arenal y las cotas de la cala ya coincidian con MDT05 y la arena ya estaba pintada
(pagina 23_04). El hueco era el borde rocoso noroeste de la cala: 95 nodos ajustados. Parte de la plataforma con cota MDT05 de 1 m estaba sumergida hasta -5,7 m. Restauracion solo en subida acotada por el
poligono trazado sobre la ortofoto (u 136-196, v 193-252); las celdas sin cota MDT
siguen bajo el mar. Roca y espuma anadidas a la pagina 23_04 preservando la arena.

Reproducir: `python3 pipeline/pilots/playas_costa_quebrada.py pescador --base 8e7858baf57f124d4fe21a954c01bbe62552a496`.
Verificacion: `godot --path game --headless --script res://scripts/tests/PescadorSmokeTest.gd` (12 comprobaciones).
