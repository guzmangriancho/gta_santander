# Caseta de Bombas de Gamazo

Sustituye el bloque genérico de la parcela catastral `6124701VP3162C` por el exterior de la sala de bombas rehabilitada. La huella nativa (21,65 × 11,12 m) se cotejó con la cubierta en ortofoto PNOA y con las fotografías del proyecto. El hastial oeste tiene una arquería acristalada de tres vanos y un óculo; el este, tres ventanas. La fachada del foso conserva la serie de arcos, la puerta central, los recercados de sillería y el motivo de rombos. La cubierta de teja tiene dos aguas. El zócalo del edificio baja hasta el terreno existente sin intervenir en el pavimento ni en el dique. No se modelan el interior, la maquinaria ni vehículos.

- [Red de Patrimonio Industrial: sala de bombas](https://redpatrimonioindustrialcantabria.org/portfolio-item/sala-de-bombas-del-dique-de-gamazo/), historia y fachada. Su marcador indica el conjunto, no la huella del edificio.
- [Rehabilitación del dique y explanada](https://portusonline.org/rehabilitacion-del-dique-y-explanada-del-muelle-en-gamazo-2/), vistas aéreas, testeros y borde de foso.
- [Fotografías de la Caseta restaurada](https://mulecarajonero.com/santander-la-caseta-de-bombas/), arquería, rombos y fachada al foso.
- [PNOA, ortofoto IGN](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=436021%2C4812320%2C436302%2C4812510&WIDTH=1686&HEIGHT=1140&FORMAT=image%2Fpng).

`python pipeline/landmarks/caseta_bombas.py` genera la zona y los dos GLB; usa como base el árbol publicado `071cd368`. En `c_31_11/buildings_mesh.bin` elimina 18 caras del bloque nativo sin alterar los vértices, normales ni índices de otras construcciones. Calzada, carril bici, explanada, pretil, paso y vaso de Gamazo quedan como estaban en la base. La zona nueva usa colisión perimetral independiente; el acristalamiento no es practicable.

`godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasetaBombasSmokeTest.gd` prueba colisión exterior, suelo, paso de la explanada al foso, carga y recarga. Tres recorridos de peatón en ambos sentidos. `CasetaBombasCapture.gd` permite componer el antes sobre el mundo y las zonas de la base y el después desde las mismas cámaras.
