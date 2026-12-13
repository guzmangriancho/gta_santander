# Parque y senda de Mataleñas

- [Turismo Santander](https://turismo.santander.es/que-hacer/paseos-por-santander/senda-matalenas) sitúa el parque junto a la senda, con varios enlaces peatonales, una zona verde y un circuito. El recinto se identifica por OSM `109731281`; se conservan la vuelta del estanque `820205737`, los caminos de la rosaleda y el enlace del acantilado `68332556`/`820464424`. No se rehacen el Faro, Los Molinucos ni el campo de golf.
- [PNOA Máxima Actualidad, IGN/SCNE](https://www.ign.es/wms-inspire/pnoa-ma), CC BY 4.0. EPSG:25830, `436212,4814550,436572,4814910`, 360 m, norte arriba. Se usó para la posición general de la laguna y el arbolado; las copas ocultan parte del borde. [MDS de Cantabria de 2018–19](https://geoservicios.cantabria.es/inspire/services/MDT/MapServer/WCSServer) ayuda a distinguir el vaso bajo del paseo. La geometría local se ajusta al mapa jugable, no es un levantamiento de obra.
- [Por Santander](https://porsantander.com/articulos/divulgacion/matalenas_de_jardin_privado_a_parque) muestra la laguna alargada, barandillas y paseos en 2023 y 2025. [El Diario Montañés](https://www.eldiariomontanes.es/santander/escondia-estanque-matalenas-20260819141738-nt.html) fotografió el vaso vaciado en agosto de 2026; [la pregunta al Pleno del 16 de septiembre](https://www.santander.es/ayuntamiento/gobierno-municipal/propuestas-grupos-politicos/grupo-municipal-socialista/pregunta-114) documenta la intervención. Se representa el vaso bajo/vaciado, sin afirmar su estado actual. El fondo, los taludes y la isleta arbolada se simplifican; no se copia la rotura puntual del muro ni se añade fauna.
- [Paisaje Libre](https://paisajelibre.blogspot.com/2015/11/parque-matalenas-jardines-visitar-santander.html) documenta el jardín formal y las palmeras. Se rellena la rosaleda entre los caminos existentes, sin duplicar sus superficies. Se reutilizan plátanos y palmeras del catálogo como masas de sombra, no como inventario de ejemplares; el área infantil mantiene su superficie original y no se recrean sus aparatos.

## Construcción y pruebas

Se bajan solo 31 vértices bajo el vaso, hasta 2,388 m, en `c_31_16`. Se actualizan las normales vecinas y la altura de colisión. Ninguna celda incidente en esos vértices corta GTAR, marcas o GTAP. Muros, barandilla y alcorque central están fuera de la huella de los caminos; se conservan los binarios nativos de calzada, marcas, senderos y edificios. El material del lodo se genera en el script.

20 comprobaciones Godot, incluidos ocho recorridos completos sin saltos (paseo del estanque, rosaleda, senda del acantilado y enlace norte, cada uno ida y vuelta). En el control las ocho rutas también pasan; siete registran los mismos frames y la vuelta del acantilado difiere en tres frames. Se comprueba la colisión lateral de la barandilla, la altura del vaso, F5 y descarga/reentrada. Las seis tomas F1 son idénticas al control con el mismo terreno rebajado y sin la zona. Frente al mapa original, cuatro tomas F1 que encuadran el vaso sí cambian a causa del relieve; las dos tomas de control exterior son idénticas. No se midió rendimiento.

```sh
python pipeline/landmarks/matalenas_parque.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MatalenasParqueSmokeTest.gd
CAPTURE_DIR=/tmp/parque-matalenas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MatalenasParqueCapture.gd -- parque-matalenas
```
