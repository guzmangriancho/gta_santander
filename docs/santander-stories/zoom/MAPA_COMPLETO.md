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

Cada rodaje conserva su encuadre coordinado por defecto. Solo si los dos tramos han acordado la vista alta del Mundial, activa `STORIES_K1_MUNDIAL=1` al capturar. Cambia únicamente `k1`: cámara `(750, 2100, 800)`, objetivo `(-525, 4, -1450)`, FOV vertical 56°. Usa una carpeta nueva: la plantilla no sobrescribe PNG existentes. Con `ONLY=k1` puedes comprobar ese encuadre sin repetir los demás planos.

Una ciudad completa no cambia el empalme: el primer fotograma de un episodio encadenado sigue siendo el último cuadro literal del máster anterior.
