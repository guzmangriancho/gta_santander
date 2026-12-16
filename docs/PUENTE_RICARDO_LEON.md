# Puente de la calle Ricardo León (Santander)

En `c_21_10`, el tramo OSM 31910007 conecta la rotonda al noroeste con el cruce que se abre al sureste. En la ortofoto y las vistas de calle se ven sendas aceras de tono rojizo con barandilla azul, un paso de cebra en cada salida y un camino curvo independiente al suroeste de la rotonda. Las afueras del cruce sureste y el paseo independiente quedan fuera de la obra.

El generador sustituye el tablero y las aceras en la malla nativa. Retira las caras de la acera antigua que sobresalían dentro de la calzada y sustituye solo las cuñas que duplicaban los accesos a los pasos. Los bordillos del paso noroeste se rebajaron; en el sureste se conserva el paso sobre el firme existente con un tramo corto repuesto en la junta, sin borrar la isleta más adelante. Las marcas de los pasos se ajustaron a la nueva rasante. La rasante y los bajos del puente son aproximaciones de juego, no un levantamiento topográfico. No se reedita el nudo ni se cambian los giros del tráfico IA; las cotas del grafo se ajustan en el tramo y las bocas.

Pruebas Godot del tramo y sus bocas: cuatro trazas de coche en ambos sentidos (163/163 cada una, mínimo tres ruedas en apoyo), empezando y terminando en las calles retenidas, hasta unos 12 m al otro lado de cada empalme. A pie, cada acera 94/94 en ambos sentidos, y cada paso de cebra 28/28 en ambos sentidos. No se probaron todos los giros posteriores al cruce sureste ni los gálibos de vehículos altos.

Para reproducir, ejecutar `pipeline/bridges/puente_ricardo_leon.py` con `--source-chunk` anterior al arreglo y `--output-chunk` independiente. `pipeline/tests/road_rim/prepare_ricardo_ties.py` genera las rutas de prueba con `--source-chunk`, `--built-chunk` y `--qa-dir`. No aplicar el generador una segunda vez sobre su propio resultado.

Referencias: [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma), IGN/CNIG bajo CC BY 4.0; vistas de calle de agosto de 2026, consultadas como referencia, no copiadas en el juego.
