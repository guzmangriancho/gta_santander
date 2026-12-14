# Pasos inferiores de carretera

`sites/centro_botin.json` es la primera ficha. El código común combina dos calzadas de un paso inferior de vano único. No convierte automáticamente los túneles de OSM, ni presupone que un túnel peatonal o con dos tubos tenga la misma sección.

1. Verificar los dos accesos y el trazado con ortofoto y fotos a nivel de calle. Registrar en la ficha los tramos del grafo y su orden, sentido, longitudes, sección, guías de boca y fuentes. Un cambio de eje requiere comprobar carriles, muros y accesos laterales.
2. Fijar qué alturas están medidas y cuáles son aproximaciones de diseño. Revisar a mano las guías de los muros, tapa y rampa de cada boca. El relieve de superficie no mide la solera bajo cubierta.
3. Exportar a `--base` los chunks y los recursos locales que se recortarán, desde una revisión limpia antes de aplicar el propio túnel. La salida `--root` es una copia de trabajo, no la rama publicada. Para dos túneles que comparten un chunk, la entrada de cada obra debe conservar las correcciones de la anterior; el generador rechaza superponer otro túnel en un chunk ocupado para no sobrescribir el contorno. En ese caso se deben combinar las máscaras y producir un único fichero. No ejecutar la misma ficha sobre sus resultados como base.

```sh
python -m pipeline.tunnels.build pipeline/tunnels/sites/centro_botin.json --base /ruta/base-limpia
```

Dependencias de generación: Python 3, NumPy, Shapely 2.1 o posterior. Las mallas resultantes no necesitan Python en juego. El contorno opcional `GTCT` corta los triángulos originales siguiendo el muro, con las cotas originales fuera de la abertura. Se deja intacta la rejilla `GTAT` y su mapa de alturas para consultas de terreno; no se usa ninguna de ellas como colisión dentro del recorte. Un contorno se usa tanto cerca como en transición, y como colisión cerca. El mapa general de superficie no se rehornea.

La ficha también produce itinerarios de prueba. Comprobar ambos sentidos, la colisión en cubierta y calzada, y volver a comprobar la boca a altura de coche y en cenital con luz diurna. Los recortes de la malla del mar y la física de agua del coche usan la misma región seca; la cota del mar no cambia.

```sh
godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/RoadTunnelSmokeTest.gd -- centro_botin
```

En el Centro Botín se conservan los Jardines de Pereda encima. No se reconstruye la entrada al aparcamiento de Alfonso XIII ni se usa para llegar de una boca a la otra. El gálibo de diseño es de 5 m; la cota de la calzada interior es estimada.

## Antiguo túnel de Tetuán (Pombo)

La variante peatonal usa el eje de OpenStreetMap [423610106](https://www.openstreetmap.org/way/423610106) y sus dos enlaces existentes. El [proyecto municipal](https://www.santander.es/content/antiguo-tunel-tetuan-se-convertira-itinerario-peatonal-ciclista) describe 290 m de túnel histórico, alturas de 3,25 a 3,60 m y una galería oriental de 65 m abierta al norte. Los 327,6 m del eje OSM en el juego se refieren a otra extensión: no son la longitud de la bóveda histórica. La sección de 3,80 × 3,45 m, el punto de transición a la galería y la rasante se han ajustado para encajar en el juego; no son un levantamiento. No se tocó el grafo de tráfico ni se modeló ningún acceso de autovía.

```sh
python -m pipeline.tunnels.foot_bore pipeline/tunnels/sites/tetuan_pombo.json --base /ruta/copia-de-08369565
godot --headless --path game --fixed-fps 120 --script res://scripts/tests/FootBoreSmokeTest.gd
```

El generador usa la malla de superficie original o el contorno existente, si lo hay, para abrir solo las bocas. Retoca el pavimento local, sin regenerar el terreno fuera de ellas. La prueba comprueba el suelo, el terreno por encima de la bóveda y el recorrido a pie en ambos sentidos. `FootBorePreview.gd` produce vistas de geometría con materiales simplificados, no capturas de la escena completa.

Pombo divide la estructura de la bóveda y las bocas por chunk para que cada acceso cargue desde su aproximación, aunque no se haya montado el tramo central. `TunnelGameCapture.gd` usa las mallas y materiales del juego, con sombras, copas de árboles, POI pesados y detalle automático de fachada desactivados para dibujar por software.

## Túnel doble de La Albericia (S-20)

La ficha `sites/s20_albericia.json` emplea los dos ejes OSM de La Albericia, uno por sentido, de unos 215 m cada uno entre los nodos marcados como túnel. La ortofoto PNOA y la foto de calle dan la posición y el tipo de boca de hormigón; los puntos exactos, rasantes y sección son aproximaciones para el juego. La cubierta urbana conserva calles de superficie: Ignacio Aguilera, La Gloria, Foramontanos y Mateo Escagedo Salmón. No es un tablero exento.

`twin_bore.py` genera ambas calzadas, estructuras y recortes juntos, leyendo una copia limpia. Conserva la rejilla de terreno, los grafos y las calles de cubierta. Las estructuras están divididas por chunk. El enlace siguiente hacia El Alisal–Corbán queda fuera de esta ficha.

```sh
python -m pipeline.tunnels.twin_bore pipeline/tunnels/sites/s20_albericia.json --base /ruta/copia-limpia
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/TwinBoreSmokeTest.gd -- s20_albericia
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/S20SurfaceSmokeTest.gd
```
