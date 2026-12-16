# Carreteras en el borde artificial

La ampliación de Somo y Pedreña tiene sus propios finales (`SOMO_PEDRENA.md`). Aquí se documentan las tandas fuera de esa ampliación. El objetivo es retirar asfalto, rutas de tráfico, aceras asociadas y traza del mapa, no cubrir la caída con una valla sobre el mismo asfalto. Se conservan los caminos de peatones y los accesos vecinos. En autovías de sentido único se verifica una salida o entrada alternativa real; no se da por buena una calzada sin continuidad.

## Canal occidental, primer grupo

- Dos fragmentos separados de una pista retirados junto a Senda del Litoral; se conservan la senda y las vías vecinas.
- Tres finales de vía en terreno firme (Barrio El Monte y dos viales locales), separados por 30, 38 y 56 m de recorrido del corte anterior. Se dejó firme para maniobrar y cierre bajo, sin prolongar el grafo por la ladera. No se tocó la autovía.
- El parche no regenera el terreno, edificios o Santander. Recorta las caras horizontales y los laterales del asfalto, actualiza los grafos locales y borra el dibujo de carretera de las texturas de terreno donde ya no hay calzada. El recorte de fuente en `datos_reales/road_terminals.json` también se aplica al mapa.

`datos_reales/road_rim/canal-occidental-01.json` fija sus cinco cortes en coordenadas de fuente y aristas de juego. Para reconstruir a partir del mundo del commit anterior:

```sh
python3 pipeline/pilots/apply_road_rim.py /mundo/base datos_reales/road_rim/canal-occidental-01.json /tmp/mundo-pruebas
MAP_WORLD=/tmp/mundo-pruebas python3 pipeline/build_map.py
```

Pruebas Godot en `pipeline/tests/road_rim/`, con `TEST_WORLD` y `PROBE_CASES`. Las rutas de coche en `canal-occidental-01-routes.json` usan `pipeline/tests/somo/terminal-drive.gd` y `DRIVE_ROUTE`. Referencia cartográfica: [IGN PNOA](https://www.ign.es/wms-inspire/pnoa-ma) y geometría de las vías OSM del repositorio. Las demás zonas van en tandas aparte.

## Pase automático para el mapa completo

`audit-priority.json` recoge las 112 entradas del inventario original. Se evalúan todas, pero el pase no imprime una solución forzada. Somo y el primer piloto tienen su propia comprobación. Las calzadas separadas, los sentidos únicos sin alternativa comprobada, los accesos a edificios y el terreno sin margen suficiente quedan fuera del recorte. Para aceptar un cruce, quedan dos ramales utilizables y no terminan en el mismo borde. Si no, el programa busca el primer final corto que deje anchura de giro, pendiente moderada y un acceso de coche continuo. La salida registra por separado cada candidato aplazado.

Desde el mundo anterior al pase (no sobre el resultado ya recortado):

```sh
base=/ruta/al/mundo-base
qa=/tmp/fin-vias
mkdir -p "$qa"
audit=datos_reales/road_rim/audit-priority.json
python3 pipeline/pilots/survey_road_rim.py "$base" "$audit" "$qa/survey.json"
python3 pipeline/pilots/plan_road_rim.py "$base" "$audit" "$qa/survey.json" "$qa" --rejected datos_reales/road_rim/auto-qa-holds.json
python3 pipeline/pilots/apply_road_rim.py "$base" "$qa/batch.json" "$qa/world"
python3 pipeline/pilots/merge_rim_terminals.py /ruta/al/road_terminals-base.json "$qa/batch.json" "$qa/manifest.json"
MAP_ROAD_TERMINALS="$qa/manifest.json" MAP_WORLD="$qa/world" python3 pipeline/build_map.py
python3 pipeline/tests/road_rim/prepare_probes.py "$qa/batch.json" "$qa/world" "$qa" "$base"
python3 pipeline/tests/road_rim/check_map.py "$qa" "$qa/world" "$base"
```

Las pruebas de Godot usan `test-rays.json` y `test-routes.json` como las del piloto. Los descartes de `auto-qa-holds.json` corresponden a esta revisión del terreno o a un acceso que falló en el juego. El primer pase aceptado aplica 13 finales cortos (12 vías OSM); el registro `auto-disposition.json` indica qué quedó fuera y por qué. No se ha recortado ninguna autovía ni se ha cambiado el terreno. `auto-plan.json` fija las posiciones para reconstruir la entrega verificada; no hace falta volver a decidirlas para cargarla.

## Segundo pase automático (reglas ampliadas)

El mismo programa clasifica ahora los casos que el primer pase aplazaba: finales en cruce real (sin exigir margen al cruce, que ya existía), retirada de tramos aislados cortos cuando el cruce de origen conserva continuidad, finales cortos relajados donde el terreno es estrecho, y cierre deliberado en el sitio cuando cortar más dejaría casas sin acceso (`cap_here`, retira 0,8 m y la barrera). El grafo de cada vía recortada se poda por distancia recorrida, no solo por el polígono, para que una curva no reentre en el recorte; las mallas de las demás vías se protegen una a una. Las rutas de conducción se corrigen con la altura real de la malla (`mesh_route_heights.gd`).

`auto2-plan.json` (32 finales) y `auto2-disposition.json` recogen la decisión de cada candidato; `auto2-holds.json` los que aun así quedaron fuera: calzadas y ramales de autovía (10), áreas ligadas a esos ramales (Maliaño S-10, Menéndez Pelayo, El Bojar), vías sin superficie física transitable ya antes del cambio (11, incluidas dos fantasma sin malla), el caso CA-141 de tres terminales, El Ramo-Liencres y un servicio cuyo final empeoró al cortar.

## Relieve de fondo y Avenida de Burgos

El MDT decorativo de Peña Cabarga quedaba por encima del terreno jugable en parte de la franja sur. El generador ahora sumerge el fondo dentro de todo el rectángulo del mundo y deja dos celdas de margen antes de elevarlo. No cambia el terreno, el agua ni los colisionadores jugables. Se conserva la cota de la cumbre y se comprobó la vista desde la Grúa.

El barrido de vías troncales de doble sentido seleccionó un final 20 m antes del borde en Avenida de Burgos: primer punto con 13 m de margen de tierra, pendiente de hasta 8 %, sin edificios en la cola ni obstáculos en el giro, y al menos 19 m de acceso conservado. `trunk-burgos-plan.json` guarda el resultado. La prueba completó 34/34 puntos con cuatro ruedas, 37 rayos y mapa concordante. El Bojar no supera esa regla: el tramo corto queda paralelo al borde y necesita remontar más de una arista. Este cambio no recorta calzadas de autovía ni sus enlaces.

## S-10, Maliaño: última salida real

Se recortan los ramales que solo llevan al límite, no se añade ninguna rotonda ni giro. Se conservan la salida hacia Alday, la incorporación real desde La Cerrada y la conexión local que sigue sirviendo a Maliaño. El pase eligió 26 aristas (15 vías fuente, seis celdas) mediante direcciones y uniones físicas. Desaparecen 1.511 m de la calzada hacia el borde y 568 m de la contraria, más los ramales que solo daban al tramo retirado. El mapa se genera con los mismos intervalos. En cruces a nivel distinto se elimina la calzada elegida sin arrasar la calle o el tablero que pasa por encima. Se conservaron explícitamente los otros grafos de carretera, las sendas y las capas del mapa que no son vías.

`plan_motorway_rim.py BASE AUDIT OUTPUT --target-prefix e_23_ --target-prefix e_24_` reproduce el plan desde el mundo anterior. `maliano-last-exit-frontier.json` recoge las alternativas y los viales de servicio con cortes preexistentes que quedan para revisión local. Verificación: 703 rayos de carril conservado, tres recorridos completos por conectores de carril existentes, y sondas por cota bajo un puente y dentro del túnel retirado. El asfalto de las rampas conservadas queda en las zonas compartidas de empalme.

## S-30: Ronda de la Bahía

El mismo pase (`--target-prefix e_17_`) recorta las dos calzadas del borde hasta sus movimientos disponibles en los enlaces reales. También retira los conectores que solo daban acceso a las calzadas retiradas, sin recortar ninguna calzada principal A-67 ni S-20. `s30-last-exit-frontier.json` fija los seis movimientos que siguen abiertos y el conjunto retirado. El recorte suma 5,76 km de calzadas S-30 y 2,72 km de ramales, sumados por ambos sentidos y aristas, no como longitud lineal de autopista. Se conserva el resto del grafo y del mapa. Las seis pruebas de conducción cruzaron los enlaces. El único fallo de los 471 rayos de carril reproduce el mismo contacto con el terreno en el mundo anterior, en el mismo punto de un ramal; no se ocultó ni se contó como aprobado. Cinco de los seis recorridos conservaron cuatro ruedas, y ese ramal conserva como mínimo dos durante el trayecto.

## A-67: última salida real, con su dependencia S-20

`--target-prefix e_11_` descubre el tramo A-67 que termina en el borde y las calzadas S-20 cuyo único movimiento continuaba hacia ese tramo. No se abre un giro nuevo. Quedan los movimientos existentes de la N-611 en Otero y La Esprilla y la conexión real que sigue por la S-30. Se retiraron 49 aristas: 4,18 km de calzadas A-67, 3,25 km de calzadas S-20 y 0,38 km de otros enlaces, sumas por sentidos. El ampliado del recorte a la S-20 no modifica los puentes y pasarelas hechos a mano: sus seis celdas (Arenas, Justo Colongues, Repuente, Monte y Vicente Trueba) conservan idénticos archivos, entradas y máscara de pavimento.

Los seis movimientos de prueba se completaron con cuatro ruedas; 488 rayos de vía conservada pasan. Los hombros compartidos en los dos empalmes conservados quedan en su cota original, no son tramos de calzada navegable retirados a medias. Los dos pasos de prueba que cruzan junturas sin carril de IA exportado se verifican en la superficie física que ya existía. La traza del mapa usa los mismos cortes de origen y el terreno jugable queda intacto.

## El Bojar y acceso de Maliaño

En El Bojar se eliminan 74 m de la cola de la vía troncal hasta el cruce existente, conservando los dos accesos laterales. El barrido también retira 24 m de un vial de servicio en Maliaño hasta su cruce existente. Su OSM de origen contiene dos componentes: la manifestación por componente comprueba longitud y coordenadas, y conserva intacto el otro componente. Los dos recorridos por los accesos retenidos pasan; 8 sondas de retirada sin restos de firme ni traza en el mapa. Ninguna carretera nueva.

## Finales compactos con acceso conservado

`plan_compact_rim.py` prueba cierres estrechos cuando no cabe una zona de giro completa. Exige que la huella de la valla quede en seco y sin edificios, comprueba la rasante y no recorta por delante del último acceso registrado. El primer pase válido recorta 8 m de CA-141, 13 m de un vial de servicio y 5 m en Santa María. El carril y el mapa acaban en el mismo sitio. Pasan las 156 sondas de firme y los tres recorridos completos; el vial empinado registra dos ruedas durante un instante tanto en el mundo anterior como después. El servicio que no acabó su recorrido de prueba no se instaló.
