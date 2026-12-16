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
