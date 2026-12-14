# Caminos y aceras: superficie peatonal común

El compilador distingue los caminos OSM a nivel de calle con acabado duro
confirmado. Sus cubiertas pasan a la misma malla de aceras, con la misma cota
base y la misma baldosa en coordenadas de mundo. Las rampas, pasos elevados,
puentes, escaleras, vías y jardines no se convierten en acera. Los acabados
curados de Cañadío y El Camello conservan sus reglas de malla peatonal. Los
caminos cuya superficie real no está comprobada conservan el acabado anterior.

Para el mapa jugable ya editado se usa una migración, no una reconstrucción
completa del terreno: divide caras existentes GTAP en su plano 3D y traslada a
GTAR solo la parte con fuente OSM. Los grupos de calzada y marcas se copian
byte por byte. En el puerto y en el túnel se usan las caras supervivientes, no
se recrean superficies bajo los recortes GTCT ni se añaden nuevas en esas
celdas. Los enlaces fuera de esos recortes se prueban a partir de extremos de
caminos y bordes físicos: como máximo 2,5 m, pendiente limitada y solo con
suelo ya reconocido como pavimentado en la máscara. La máscara no suma una
segunda colisión; es el acabado de base/LOD. La fase de atlas de abajo
retira los recubrimientos sin tocar la rasante ni el ancho del solado.

Sobre un árbol limpio de la cadena portuaria (89d3523):

```sh
OPENBLAS_NUM_THREADS=1 python -m pipeline.pavement_migrate --connect
OPENBLAS_NUM_THREADS=1 python -m pipeline.pavement_migrate --connect --write
python -m unittest discover -s pipeline/tests
```

Esta pasada procesó 429 celdas jugables y trasladó superficies en 117;
17 celdas recibieron enlaces cortos. El análisis no supone que cada celda
necesite pavimento ni que la cartografía cubra todos los pasos. El algoritmo
no conecta a ciegas donde el borde, material o nivel no esté confirmado.

## Cobertura de fondo y retirada de planos visuales

Después de migrar las aceras, `pipeline.pavement_substrate` produce un solo
atlas de terreno para ambos LOD. Rasteriza las caras acabadas de acera y
calzada a su nivel, sin proyectar puentes ni túneles a otra altura. A estos
trazos añade el pavimento de base que ya estaba verificado y conserva los
pavimentos que servían de acabado sin geometría exclusiva, pero solo sobre
suelo seco existente. En una celda con GTCT se comprueba el recorte final,
no se usa el suelo anterior para rellenar el agua. Las reglas de zonas que
pintaban planos duplicados se mantienen como registros `atlas_suelo`; ya
no emiten mallas ni cota adicionales. Cañadío y El Camello se mantienen
como materiales aplicados sobre sus mallas físicas, no como planos nuevos.

Regenerar pasando el directorio de materiales anterior a la unificación:

```sh
python -m pipeline.pavement_substrate /tmp/pavimento-unido --source /ruta/pilot_coastal_materials_anterior
```

Copiar el contenido de `pavimento-mapa` del resultado a
`game/pilot_coastal_materials/pavimento-mapa` (incluido `unified.tres`),
y las dos definiciones de superficies en sus rutas relativas. Importar las
texturas en Godot y ejecutar `PavimentoMapaSmokeTest.gd` con renderizador.
En esta revisión, las 629 costuras compartidas de tesela coinciden píxel por
píxel. Pasan los controles de verde, agua de la bahía, agua de la dársena,
material compartido entre LOD, y las pruebas de paso de Calderón y Molnedo.

## Bloques de acera físicos (revisión posterior)

Con `physical.tres` y el marcador de geometría del índice activo, el shader no aplica baldosa al suelo; conserva
el canal de asfalto para el LOD. `pavement_blocks` aprovecha el atlas de la
revisión anterior solo como dato de partida. Completa un bloque cerrado si
el pavimento y una acera física lo respaldan. Se decide una sola vez para el bloque
completo, antes de cortarlo por celdas. También prolonga las entradas
pavimentadas hasta los bordes verificados. Recorta en edificios, zonas verdes,
calzadas, túnel y costa; en una celda con GTCT también verifica que siga
existiendo terreno seco. El paseo portuario usa el mismo material y UV de
mundo que la acera, sin cambiar los materiales del muro ni su geometría.
La cota normal de la acera es +0,235 m sobre la rasante, que da 0,15 m
sobre una calzada ordinaria. No se aplica a accesos de otra cota ni al agua.

Desde los bins anteriores a esta pasada (`7ccc471`) y su atlas de partida:

```sh
OPENBLAS_NUM_THREADS=1 python -m pipeline.pavement_blocks --tiles game/pilot_coastal_materials/pavimento-mapa --write
```

Es una fase incremental posterior al compilado y a las obras de puerto y
túnel. `run_pipeline.py` reconstruye el mundo base y no reinstala por sí
mismo las obras; no ejecutar el postproceso antes que ellas. La pintura de
acera de los mapas anteriores queda compatible cuando no existe el marcador.
Esta pasada no modifica el LOD lejano para añadir una malla global.

La banda ciclista de adoquín puede compartir la baldosa solo donde ya existe
una cara física a la cota normal y el trazado cartografiado atraviesa una
plaza pavimentada o el entorno inmediato del cantil. Se trasladan las caras
reutilizando el plano 3D original. Conservan el recorrido y el apoyo, aunque
el colisionador pasa al grupo de aceras. No se convierten los carriles bici
de asfalto, pendientes, vías separadas ni carriles sin firme confirmado.

El bordillo lleva una pieza de piedra de unos 22 cm de ancho donde se tocan
la acera y la calzada. No duplica la pared vertical de la acera ni cubre las
marcas del paso de peatones. Cerca de una plaza pavimentada se acepta cerrar
un hueco corto entre el pavimento real y el borde vial. Un parque, árbol o
sendero de arena no se toma como señal de acera; se conserva el verde
cartografiado y cualquier sector sin evidencia suficiente.

### Isletas de rotonda y bordes protegidos

Se buscan anillos cerrados OSM a nivel de calle con una isleta ajardinada
cartografiada, sin un paseo pavimentado trazado que la atraviese. Solo se
recortan las caras de acera sobrantes dentro del anillo, fuera de la calzada;
se conserva el suelo y el parque. Cuando se solicita `--ring-preview`, el
mismo suelo puede admitir una franja física de piedra de 55 cm sobre el borde
interior, siempre que no se solape con la calzada ni con la zona ajardinada.
La opción de prueba no activa el modo de mapa completo. Los remates que no
se deben modificar se guardan en `config/pavement_preserved_edges.json`,
fuera de ampliaciones, nueva piedra o recortes de isleta.
