# Aparcamiento automatizado: 225 plazas adicionales verificadas

Paquete local sobre `162c1cc7bfe381f00662b6916d5c9858edfa5b37`. Siete GTAR en la ruta que carga el mapa. No cambia el índice, el cargador, el grafo ni la conducción.

| Ubicación (vía OSM) | Plazas nuevas | Intervención |
|---|---:|---|
| San Roque, fila norte (679675477) | 38 | Bolsillo generado, acera continua mínima 7,90 m |
| Santa María Micaela (1382813467) | 9 | Misma regla, acera mínima 2,01 m; no incluye las 13 del piloto manual |
| Recinto 365957972 | 3 | Pintura en firme existente |
| Hospital de Liencres, recinto 453081163 | 5 | Pintura en firme existente |
| Recinto 65474720 | 4 | Pintura en firme existente |
| Recinto 66334290 | 166 | Pintura en firme existente, dos teselas |
| **Total** | **225** | **6 ubicaciones; 7 teselas** |

Sobre las 1.000 plazas nuevas en 23 recintos del lote anterior: 1.225 distribuidas en 29 ubicaciones entre los dos lotes, sin contar las tres de partida. No es un censo de las plazas reales. El lazo, las bolsas de Gerardo Diego, Los Castros y los demás candidatos no probados no forman parte del paquete. Sin azul, amarillo ni ZBE.

## Reproducir y comprobar

Desde la raíz de este código, contra una copia de `162c1cc`, con las dependencias de Python del pipeline instaladas, sin tocar su mapa:

```sh
python -m pipeline.marcas.approved_parking --base /ruta/al/base \
  --manifest docs/generacion_isla/parking_increment/approved.json \
  --out /ruta/nueva/fuera/del/base
```

Omitir `--out` para inventariar estados sin escribir. Solo los registros `approved` materializan mallas. El manifiesto fija los SHA-256 base y final. Las dos filas se regeneran desde la evidencia geométrica medida y registran accesos, pasos, verificaciones de soldadura y recorrido; los cuatro recintos se reproducen reaplicando los triángulos aprobados de pintura guardados en `approved_faces/`, con su geometría de entrada y sus fuentes en `evidence/`. Las GTAR resultantes deben coincidir byte por byte. Las líneas y señales previas se conservan como prefijo exacto de la sección de detalles. En los cuatro recintos no cambia ningún grupo de firme o acera; en las dos calles el grupo principal se conserva y se actualiza solo el firme secundario y el borde de acera local.

Para reproducir el QA en una copia con las mallas finales, copiar las tres especificaciones `sanroque-drive.json`, `micaela-drive.json` y `parking-routes.json` a `data/processed/world/interchange_tests/` de esa copia. Ejecutar Godot `--headless --path game --disable-render-loop --fixed-fps 60 --script <ruta-absoluta-a-evidence/parking-drive.gd> -- <nombre-sin-.json>` para cada una; `loader.gd` se ejecuta con la ruta absoluta de `loader-fixture.json`. No se modifica el controlador para ninguna prueba.

Resultado sobre las siete teselas a la vez: cargador 7/7; San Roque 185/185 y 223/223; Micaela 67/67 y 63/63; regresión del acceso base 97/97. Las cuatro rutas de calle mantuvieron cuatro ruedas apoyadas. Los cuatro recintos agregan únicamente pintura y se inspeccionaron antes con las mismas mallas; no se confunde la regresión de conducción con un recorrido de cada plaza. Las vistas de las dos calles se volvieron a inspeccionar tras partir los fragmentos del bordillo viejo en los extremos del recorte. Registros adjuntos en `evidence/`.

Fuentes: [© colaboradores de OpenStreetMap, ODbL](https://www.openstreetmap.org/copyright), extractos y claves en `evidence/osm-sources.json`. Ortofotos IGN/PNOA: `evidence/*-pnoa-url.txt`. Base de las superficies: mallas y grafo del juego. No publicar sin revisión del historial y la rama de destino.

## Revisión de filas con pasillo nativo y ortofoto

El modo opcional `--orthophoto-manifest` conserva el generador anterior. Lee un
manifiesto JSON de revisión (`version: 1`, `sites` por ID de vía OSM). Cada
entrada contiene `image` (PNG cuadrado relativo al manifiesto), `sha256`,
`center` (X/Z del mapa en metros), `size` (ancho en metros), `url` de origen y
`native_osm_ways` (IDs vehiculares contrastados contra la fuente OSM). Las
imágenes y el manifiesto de entrada son evidencia de QA fuera del juego. El
manifiesto no admite posiciones, orientación ni dimensiones de plaza por sitio.

```sh
python -m pipeline.marcas.isla_parkings \
  --base /ruta/al/checkout --osm /ruta/al/inventario.osm \
  --orthophoto-manifest /ruta/a/la/evidencia/orthophoto-manifest-v1.json \
  --out /ruta/fuera/del/checkout/revision-parkings
```

Se escribe un `inventory.json` y una copia de cada GTAR realmente modificado en
`preview/`. No se escriben copias de caras NPZ, fichas por tile ni archivos en la
base. Se valida el hash de cada ortofoto antes de usarla. Una coincidencia de
imagen sola no es una plaza: se exige un trayecto dirigido entre accesos
nativos, firme existente, dos separadores observados, fila continua de borde y
holgura de maniobra. Se excluyen las filas centrales en este modo. El resultado
es una vista previa y no sustituye la inspección visual, las pruebas de
conducción ni la aprobación para activar. No borrar los artefactos de replay de
las entregas anteriores hasta verificar que se pueden regenerar byte por byte.

## Incremento siguiente: Biblioteca Interfacultativa UC

Sobre `43546e44ed817eeedbf2991485c6b6486381d49b`, la fila exterior este del
recinto OSM [58646020](https://www.openstreetmap.org/way/58646020) añade
**10 plazas** y lleva el total de estos incrementos a **1.235 plazas nuevas**.
Sólo cambia `roads_mesh.bin` del bloque `c_29_13`: se añaden 220 triángulos de
pintura. Se conservan los grupos de firme y acera y el prefijo exacto de
marcas. El paquete de 225 plazas de arriba conserva su manifest y replay.
No se activan las filas centrales, secciones vecinas ni restauración de firme.

El registro central `approved.json`, en `subsequent_increments`, contiene los
hashes del GTAR base/final y del extracto OSM y ortofoto. Está separado del
registro histórico para que su `approved_parking` siga reconstruyendo el lote
de 225, sin reinterpretar aquella base. Para repetir el incremento nuevo, usar
el extracto `parking-source.osm` y el PNG congelados de QA, con el mismo camino
relativo del manifest. En mantenimiento se puede extraer la entrada con
`jq '.subsequent_increments[] | select(.id == "orthophoto-native-outer-1") | .replay.orthophoto_manifest'`.
Ejecutar el generador del apartado anterior contra una copia de `43546e44`, y
comprobar el digest resultante. El extracto y PNG no se duplican en el repo.

QA en Godot 4.8: el cargador conserva el grupo y carga los 220 triángulos; 50
rayos en firme de las diez plazas, y vuelta dirigida de 128,8 m completada
65/65 desde la entrada hasta la salida, con cuatro ruedas apoyadas. El guion
externo de prueba tiene objetivo de 3,3 m/s, sin tocar el vehículo del juego.
El barrido del giro de cada plaza es geométrico; no se afirma haber conducido
las diez maniobras de forma individual. Fuentes de contraste:
[Universidad de Cantabria, biblioteca](https://web.unican.es/buc/Paginas/Equipamiento-INT.aspx),
OpenStreetMap e IGN/PNOA (URL y digest de la ortofoto en el registro central).
