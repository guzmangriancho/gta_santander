# Somo, Loredo y Pedreña

Variante B local. El Puntal conserva su trazado. La orilla norte incorpora Loredo; enfrente, Pedreña, su frente portuario y el golf. El enlace terrestre es el puente real de la CA-141 sobre la ría de Cubas. El relieve de Peña Cabarga es solo visual, con el MDT25 oficial. No hay carreteras, colisión ni expansión jugable al sur del fondo de la bahía.

## Referencias y límites

- [IGN PNOA](https://www.ign.es/wms-inspire/pnoa-ma) y Catastro del repositorio para costas, edificios, puerto, golf, pinar y accesos. Fairways, pantalán, abrigo, mobiliario y alturas del muelle son recreaciones para el juego. El puerto no añade un servicio activo de ferri.
- [Gobierno de Cantabria, Puente de Somo](https://www.cantabria.es/web/comunicados/w/el-gobierno-de-cantabria-declara-de-emergencia-la-reparaci%C3%B3n-integral-del-puente-sobre-la-r%C3%ADa-de-cubas-por-5-3-millones-de-euros-para-evitar-el-posible-colapso-de-su-estructura) para longitud y sección del puente. Huellas y rasantes OSM/MDT, con siete pilas visibles. Vanos y profundidad son de juego, no datos de navegación ni batimetría real.
- OpenStreetMap: relación de agua 4635235 y vía 38611300; eje 685626559. El borde de ría mantiene separados taludes, superficies intermareales y canal.
- `datos_reales/road_terminals.json` conserva estaciones UTM en la fuente que comparten el mapa y el mundo. 25 cruces de 24 vías OSM: 15 resueltos en un cruce anterior y 10 como final de vía separado del corte, entre 16 y 44 m de recorrido. No es un recuento de 25 calles distintas. No se aplica esta lista a la ribera sur de Santander.

## Repetición y pruebas

Guardar una copia de `data/processed/world` y `datos_reales/island_blueprint.json` del commit base anterior a la ampliación. El script regional nunca debe apuntar al mundo de juego. Luego:

```sh
python3 pipeline/pilots/bake_somo_region.py /ruta/temporal/somo-stage
python3 pipeline/pilots/merge_somo_region.py /ruta/mundo-original /ruta/blueprint-original.json /ruta/temporal/somo-stage/data/processed/world /ruta/temporal/somo-preview
MAP_WORLD=/ruta/temporal/somo-preview python3 pipeline/build_map.py
```

`bake_somo_region.py` reconstruye 87 celdas, `merge_somo_region.py` selecciona solo 64 para el diff y conserva el resto. `pipeline/pilots/bahia_south_backdrop.py` reconstruye el fondo con recorte IGN MDT25 EPSG:25830, extensión E427500–448500, N4798500–4812600. Fuente: [servicio MDT del IGN](https://www.idee.es/csw-codsi-idee/srv/api/records/spaignwcs_mdt).

Las pruebas viven en `pipeline/tests/somo/`. Ejecutar Godot con `--headless --fixed-fps 60 --path game --disable-render-loop --script` y la ruta absoluta del test. Pasar `TEST_WORLD` para el mundo, `BRIDGE_QA` y `PEDESTRIAN_ROUTES` para el JSON de prueba del puente creado en el stage, o `DRIVE_ROUTE` para cada itinerario guardado. Las pruebas conducen en ambos sentidos, cruzan a pie por las dos aceras, comprueban los ocho vanos y frenan en los diez finales de vía. Los límites artificiales de otras zonas son un trabajo aparte.
