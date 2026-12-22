# Ciudad completa en el zoom de Santander Stories

Desde la raíz del checkout, con Python 3, NumPy y Git:

```sh
REV=$(git rev-parse HEAD)
python3 docs/santander-stories/zoom/preparar-ciudad-zoom.py . /ruta/zoom-ciudad --revision "$REV"
export ZOOM_MAP_REVISION="$REV"
export ZOOM_CITY_DIR=/ruta/zoom-ciudad
```

Fija `REV` a la revisión exacta del mapa de las tomas. El comando obtiene de Git el índice, el terreno general, las mallas GTAB y los metadatos de cubiertas, incluso con un clon parcial. Verifica los archivos fuente antes de hornear y deja el inventario del depósito solo cuando termina. No añade el depósito a Git. Si quieres mantener la capa de datos de entrada para reutilizarla, añade `--datos /ruta/cache-datos`; comprueba la revisión de los archivos que ya haya y no los sobrescribe. Si hay archivos de otra revisión, usa una carpeta nueva. Para instalar solo los datos sin preparar el depósito, usa `preparar_datos_zoom.py --repo . --ref "$REV" --dest /ruta/checkout-de-rodaje`; el destino es la raíz del checkout, no `game/`.

La plantilla `CapturaZoom.gd` monta la cobertura antes de guardar cuadros. Para una toma con cámaras propias y `WorldManager`, llama una sola vez a `StoriesZoomHorizon.mount(wm, stage, cam, OS.get_environment("ZOOM_CITY_DIR"))` tras asentar el streaming cercano. Si devuelve `false`, no captures. Conserva el streaming fijo durante el tramo aéreo y no superpongas la vieja capa de edificios. No se cambia la distancia de dibujo del juego ni la de los planos a pie. Comprueba un fotograma alto a la resolución de entrega antes de rodar la tanda completa.

Prueba de referencia sobre `0db9028d7dc19edfb14240a057fbb01621782d8d`: 348 GTAB, 348 JSON de edificios y tres archivos de índice y terreno. Las 346 teselas con GTAB no vacío usan sus muros y cubiertas horneados. En `c_34_10` y `c_30_18` el mapa usa edificios de zona: carga los modelos nativos si están disponibles en el catálogo y, si el checkout no los tiene, usa la huella y altura del mapa como representación lejana temporal. No aceptes esa representación como sustituto de un hito en primer plano. El depósito no reemplaza los detalles nativos de cerca; el terreno general cubre las teselas cuyo suelo de detalle no está en el checkout parcial. Los techos horneados viajan dentro de los binarios GTAB; `AutoRoofBuilder` usa los JSON para detalles procedurales que ya carga el director de rodaje cerca de la cámara.

## Encuadre alto opcional del Mundial

Cada rodaje conserva su encuadre coordinado por defecto. Solo si los dos tramos han acordado el preset del Mundial r1, activa `STORIES_ZOOM_PRESET=mundial` al capturar. El `k1` fijo usa cámara `(750, 2100, 800)`, objetivo `(-525, 4, -1450)` y FOV vertical 56°. El `k2` es más abierto y se orienta con el foco de cada tramo. `STORIES_K1_MUNDIAL=1` sigue disponible para aplicar solo el `k1` fijo. Usa una carpeta nueva: la plantilla no sobrescribe PNG existentes. Con `ONLY=k1,k2` puedes comprobar los dos encuadres sin repetir los demás.

## Vuelo opcional entre dos focos

Para una secuencia aérea entre dos puntos, usa `CapturaVuelo.gd` con el mismo depósito (`ZOOM_CITY_DIR` y `ZOOM_MAP_REVISION`). Crea un JSON con ambos puntos en coordenadas del mundo; por ejemplo:

```json
{"origin": [-156, 4.14, 133], "end": [-525, 4, -1450], "wide": [-1600, 13.7, -1180]}
```

`wide` es el foco al que apunta la cámara a mitad del vuelo. Si lo omites, usa el punto medio entre `origin` y `end`. Antes de un render completo, captura los fotogramas de prueba:

```sh
CAPTURE_DIR=/ruta/prueba-vuelo ZOOM_COORDS=/ruta/focos.json AERIAL_SCOUT=1 \
  godot --path game --rendering-method gl_compatibility \
  --script "$PWD/docs/santander-stories/zoom/CapturaVuelo.gd"
```

Por defecto genera 62 PNG `ciudad000.png` en adelante, a 1080×1920. `AERIAL_FRAMES` cambia el número de cuadros. `AERIAL_KEYS=0,30,61` selecciona cuadros concretos y tiene prioridad sobre `AERIAL_SCOUT=1`. Usa una carpeta nueva para la toma definitiva. El vuelo genera solo la capa aérea: el montaje y sus empalmes, el audio, los subtítulos y los planos cercanos van por separado.

Una ciudad completa no cambia el empalme: el primer fotograma de un episodio encadenado sigue siendo el último cuadro literal del máster anterior.
