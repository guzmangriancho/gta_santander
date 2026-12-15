# Autovías de la isla: líneas de borde

15 de diciembre de 2026. Vista previa aislada de A-67, S-10, S-20 y S-30. No cambia el juego principal ni reemplaza los pilotos. No se ha subido ni fusionado nada.

El inventario cruza las aristas `motorway` y `motorway_link` del mundo horneado con el polígono jugable de `datos_reales/island_blueprint.json`. Una pieza es una arista recortada para un cuadrante, no una carretera completa. En la isla principal: 546 piezas en 52 cuadrantes. La vista previa aplica pintura exterior a 102 piezas (algunas de forma parcial), en 33 cuadrantes:

| Vía | Piezas con pintura | Metros de línea (bordes y sentidos sumados) |
| --- | ---: | ---: |
| A-67 | 34 | 7.472,730 |
| S-10 | 27 | 3.503,574 |
| S-20 | 22 | 10.717,227 |
| S-30 | 19 | 3.140,183 |

Total: 24.833,71 m de línea, no 24,83 km de carretera. Se conserva el material y la geometría del firme. Solo se añade detalle visual; no hay nuevos arcenes, cebreados, pórticos, barreras, cambios de tráfico ni colisiones.

## Qué queda fuera

| Piezas | Qué falta para intervenir |
| ---: | --- |
| 220 | Ramales: seguir la unión y la separación de carriles en el enlace completo. |
| 77 | Puentes o túneles: identificar tablero, altura y margen real antes de pintar. |
| 59 | Geometría incompatible con la regla (carriles, ancho, sentido o referencia): revisar la sección por tramo. |
| 46 | Ocho cuadrantes reservados para los dos pilotos y para el túnel de la S-20. |
| 26 | Tramos demasiado cortos con el margen actual: resolver continuidad entre piezas. |
| 16 | Sin borde continuo y fiable: solapes, firme insuficiente o interferencias. Ver las causas por lado en `decisions` del inventario. |

Cada pieza tiene una sola clasificación por prioridad; las reservadas se cuentan primero y no se vuelven a sumar como ramales o estructuras. Los huecos entre cuadrantes se dejan sin pintar para no fingir una costura limpia. Las transiciones entre carriles y los bordes con firme que continúa hacia otro vial se omiten.

`mediana-candidatos.json` es un inventario auxiliar sin cambios en el juego: propone 71 ventanas en 26 cuadrantes, con unos 9,10 km de ventanas sumadas por lado (pueden corresponder a las dos caras de la misma mediana). La criba solo busca pares opuestos de una misma vía con ancho libre y terreno aproximado sin firme a la altura del poste. Hace falta comprobar cada intervalo y los extremos, posición real de postes, tramos de transición y colisión antes de decidir si va un guardarraíl; no es un plano de instalación. No extrapolar arcenes físicos a partir de esta criba.

## Reproducción

1. Descomprime el paquete en un directorio nuevo. Comprueba `sha256sum -c SHA256SUMS` desde ese directorio.
2. En la rama local `autovias/isla-bordes-piloto`, o con `cambio-local.patch` aplicado a la base del segundo piloto, ejecuta:

   ```bash
   python -m pipeline.interchanges.perimetro --base /ruta/al/mapa-base \
     --apply /ruta/al/paquete --output /ruta/a/una-carpeta-separada
   ```

   `--base` contiene `data/processed/world/chunks/`. El comando verifica los 33 SHA-256 de origen y calcula los 33 SHA-256 de salida antes de escribir. La carpeta de salida debe estar fuera de la base y del paquete. Los archivos resultantes son reemplazos de vista previa, no un juego completo. El código no actualiza el mundo activo.
3. Para repetir la criba geométrica completa, usa el mismo comando sin `--apply`, apuntando al mismo mapa horneado. `roads-xz.json` contiene los ejes de las piezas; `preview-xz.json`, solo las líneas aceptadas. Las coordenadas locales X/Z remiten al origen E/N del plano jugable, X hacia el este y Z hacia el sur. `manifest.json` identifica los 33 binarios originales y sus equivalentes de vista previa.

## Comprobaciones y fuentes

- 510.328 sondeos geométricos en triángulos escritos. Los grupos de malla de firme y aceras se preservaron por bytes en los 33 binarios, y la secuencia de triángulos de detalle anterior se conservó exacta. La reproducción desde el paquete generó los mismos 33 binarios.
- Godot: un recorrido de muestra por cada autovía, las mismas rutas y 33 sondeos de colisión antes y después. Los cuatro recorridos terminaron con cuatro ruedas apoyadas; los resultados de comparación fueron idénticos. Las alturas esperadas de los sondeos son las del firme horneado, no las del eje lógico. No es una prueba de conducción tramo a tramo de las 102 piezas.
- La carpeta `muestras` contiene los puntos de las cámaras y los cuatro pares de conducción, además de la planta y la ortofoto. Las estructuras elevadas incompletas que se ven al fondo en S-20/S-30 ya aparecen en la base y quedan fuera de esta pasada.
- Ortofotos: [PNOA, © Instituto Geográfico Nacional / Centro Nacional de Información Geográfica](https://www.ign.es/wms-inspire/pnoa-ma). Los archivos `.url` conservan las peticiones de referencia EPSG:25830. Las vistas de planta de Godot y las ortofotos muestran una ventana de 165 m de lado, centrada en el mismo punto y con el norte arriba. Son referencias del sitio real para comparar un tramo del juego, no una autorización técnica ni una equivalencia de todo el entorno.
