# S-20 · Destinos de la isla jugable

Los dos pórticos conservan los colores, la forma y el número de salida de la referencia real. Los textos no copian el itinerario peninsular. Se usan los barrios y accesos que aparecen dentro de la isla principal del juego.

| Aproximación | S-20, seguir recto | Salida 2, ramal a la derecha |
| --- | --- | --- |
| Desde Santander | Bezana, Aeropuerto | La Albericia, Corbán, Liencres |
| Hacia Santander | Cueto, El Sardinero | La Albericia, Corbán, Liencres |

El ancla de El Sardinero es Piquío. La de La Albericia es el pabellón municipal; la de Aeropuerto es el acceso de la terminal de Parayas, no la pista. Los puntos de Bezana, Aeropuerto, Cueto, La Albericia, Corbán y Liencres están en el inventario OSM del mapa; los de Piquío y el perímetro están en `datos_reales/island_blueprint.json`. Se puede entrar o salir de la S-20 más adelante. El panel indica la ruta preferente en este enlace, no la única manera de llegar.

`python -m pipeline.interchanges.destinos_isla --base /ruta/al/mapa` verifica las diez rutas de panel, siguiendo la dirección de cada tramo del `road_graph.json` por el ramal o la continuación exactos de cada pórtico. Une trozos de la misma vía en fronteras de chunk y verifica que los tramos de la ruta y el ancla quedan dentro de la isla principal. Se comprueba el acceso por carretera próximo a cada destino, no el último paso a pie ni la conducción manual de todo el itinerario. El coste de ruta favorece autovías y vías principales y penaliza accesos de servicio; no estima tiempo. El grafo de carriles valida por separado los seis enlaces directos del desvío: recto desde cada carril y salida desde el derecho en los dos sentidos. Las flechas guían, no cambian el grafo ni bloquean un movimiento.

Continúe usando `python -m pipeline.interchanges.guiado --base ... --painted ... --output ...` para reproducir la versión con estos carteles. `--painted` debe ser la base del piloto de bordes y mediana, no el segundo pase con los carteles anteriores, para que no queden leyendas duplicadas. La malla de firme y las marcas del segundo pase no cambian. No se cambia el resto de la red.
