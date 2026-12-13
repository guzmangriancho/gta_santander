# Costa procedural del mapa jugable

Una pasada de base para la costa de Santander, Liencres, la ría de Mogro y Somo, sin mover el mar ni rehacer el contorno de las dos islas jugables. El resultado distingue piedra, arena, agua abrigada y borde portuario. Las reservas protegen el trabajo de Cerrías, Covachos, Cabo Mayor, Magdalena y las capas de los proyectos piloto. No todos los tramos reservados habían recibido el mismo nivel de detalle.

## Cómo se genera

1. Se remuestrea la línea de costa de OpenStreetMap cada 8 m. Los perfiles de terreno del MDT05, el color en la ortofoto PNOA y la cercanía de playas, muelles, calles y edificios clasifican cada pequeño tramo. La exposición a mar abierto se separa del interior de la bahía y el estuario.
2. La posición final del material y la geometría se mide en el terreno jugable. Un contorno nativo que esté a más de 70 m de la referencia no hereda la clasificación. La colocación de lastras exige además un tramo rocoso con una discrepancia máxima de 31 m y relieve que sobresalga de la superficie. El muestreo de alturas para colocar lastras y materiales usa las diagonales de los triángulos reales de la malla de 5 m.
3. Los nuevos grupos de lastras incluyen la misma geometría de colisión que se dibuja. Respetan los márgenes de calles, caminos, edificios y objetos ya colocados. Se cargan con sus parcelas. En los sectores de arena o de muelle no se ponen lastras. La orilla abrigada recibe espuma más débil, y el muelle recibe material duro donde hay indicios de infraestructura o una franja gris visible en la ortofoto del puerto. La pasada no recrea muelles, arena que falte en la malla, dunas ni barras sumergidas.
4. Se generan 122 páginas nuevas a 1 m por texel con halos de 6 m. El atlas de ejecución guarda 644 subpáginas con datos, agrupadas en 161 capas, unos 46,1 MiB de RGBA8 sin compresión. La vista de conjunto, el terreno cercano y el agua comparten ese atlas. Se mantienen byte a byte las tres páginas de Cerrías; la nueva capa pierde intensidad antes de sus bordes.

## Cobertura medida

Las longitudes se calculan por muestra ponderada. Son referencias distintas: los 102,79 km son costa OSM dentro del rectángulo del proyecto y los 92,74 km son candidatos de borde del juego, incluidas orillas de canales. De esos candidatos, 72,97 km quedan a menos de 70 m de la referencia. La salida contiene al menos una señal material o de espuma en 60,54 km de ese borde cotejado. No es una medida de kilómetros de malla añadida ni de espuma visible en todos los fotogramas.

| Clasificación del borde nativo cotejado | Candidatos | Señal relevante en los PNG generados |
| --- | ---: | ---: |
| Roca | 7,64 km | 6,98 km con máscara de piedra |
| Arena | 12,26 km | 11,86 km con máscara de arena |
| Aguas abrigadas | 18,11 km | 18,11 km con máscara débil de espuma |
| Borde artificial | 10,44 km | 10,41 km con máscara de muelle |
| Sustrato incierto | 13,07 km | 13,07 km con máscara débil de espuma, sin nueva malla |
| Reserva de trabajo previo | 11,45 km | Sin capas procedurales en las transectas |

Los tipos no definen fronteras rígidas: en los cambios de clase las máscaras se combinan. En el tramo industrial, 4,61 km de muestras clasificadas como aguas abrigadas también detectan material de muelle cerca. En total se generan 163 grupos tridimensionales con 19.590 triángulos visibles y las mismas caras de colisión. Las muestras de borde que dieron lugar a lastras suman 5,54 km; el relieve no es una banda continua de esa longitud.

De los 29,07 km de referencia real sin un borde nativo correspondiente, 23,35 km están en parcelas no activas y 5,72 km en parcelas presentes pero sin un cruce local de tierra y agua comparable. Los islotes [Mouro](https://www.openstreetmap.org/node/796592277) y [Santa Marina](https://www.openstreetmap.org/way/4808505) son ejemplos del primer caso. No se ha rellenado el mar para recobrar esos contornos ni se ha alterado el trazado ficticio del mapa. Los 19,76 km de borde del juego que no se acercan a la costa real son otra medida distinta: no recibieron capas nuevas. En una revisión posterior conviene afinar las playas principales, los bordes de muelle simplificados y los puntos de interés con datos adecuados al detalle buscado.

## Repetir y verificar

Usar Python 3.11+ con las dependencias base del pipeline y el extra `coast` de `pipeline/pyproject.toml`; usar las entradas registradas en `datos_reales/manifest.json`. Desde la raíz:

```sh
python pipeline/pilots/costa_procedural.py --audit /tmp/costa-auditoria --bake
python pipeline/pilots/check_costa_procedural.py --audit /tmp/costa-auditoria
godot --headless --editor --path game --quit
godot --headless --path game --script res://scripts/tests/CostaProceduralSmokeTest.gd
```

Si se crea una tesela nueva, importar con `compress/mode=0`, `process/fix_alpha_border=false`, `detect_3d/compress_to=0` y sin mipmaps: los cuatro canales se usan como datos, no como color con transparencia. Las comprobaciones offline muestrean tres propiedades a tierra y la espuma sobre agua, comprueban 151 uniones exactas entre páginas nuevas y comprueban las tres transiciones junto a páginas reservadas. El test del juego comprueba atlas, carga y recarga de lastras, colisión por rayos, y que Somo y la dársena de prueba no tienen lastras procedurales. Los controles de Cerrías, Covachos, Cabo Mayor y la espuma de Magdalena siguen pasando. Para comparar a la misma cámara, usar el mismo `CostaProceduralCapture.gd` en la revisión anterior y en la nueva; el argumento `old` o `new` solo pone nombre a la captura.

## Fuentes

- Ortofoto PNOA Máxima Actualidad de 2 m y MDT05 de 5 m: IGN / SCNE, [política de datos del IGN](https://www.ign.es/web/politica-datos). Peticiones y versiones de los mosaicos en `datos_reales/manifest.json`.
- Costa, calles y puntos de interés: [© colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright), extracto de Cantabria; Catastro / INSPIRE para la exclusión alrededor de edificios. Procedencia en el mismo manifiesto.
