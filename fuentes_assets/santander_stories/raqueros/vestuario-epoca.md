# Santander Stories | Vestuario del muelle

Vestuario aprobado para el episodio Los raqueros. Es independiente del catálogo de ropa básica y no sustituye el modelo del monumento. Modelos GLB en reposo, en metros, +Y arriba y +Z delante. Las posiciones locales de las 16 articulaciones son las de los cuerpos del rodaje. Las mallas de ropa se sitúan bajo los nodos correspondientes (cuerpo, hombros, codos, caderas, rodillas, pies), no bajo una sola pieza rígida. Descarga [`epoca-modelos-glb.zip`](epoca-modelos-glb.zip) y descomprime los cinco GLB y sus pivotes. Los archivos no llevan clips: reutiliza las pistas del rodaje. No cambies la escala del actor ni la raíz al sustituir el modelo de prueba.

| Archivo | Uso | Correspondencia de la estatua |
|---|---|---|
| `muergo.glb` | Muergo, chaquetón atado con cuerda | salto |
| `muergo-agua.glb` | Muergo sin el chaquetón, mismos calzones y rig | salto |
| `sula.glb` | Media camisa de lienzo y calzones gastados | cantil |
| `andres.glb` | Chaleco, camisa, pantalón largo y zapatos | de-pie |
| `muergo2.glb` | Raquero anónimo del noray, camisa de faena y calzones azul grisáceo | noray |

Para la acción de quitar el chaquetón, oculta recursivamente los 40 `MeshInstance3D` cuyo nombre empieza por `Chaqueton_` en `muergo.glb`. No ocultes las articulaciones ni los calzones. El modelo visible resultante tiene las mismas mallas a las mismas posiciones que `muergo-agua.glb`, sin sustituir el nodo ni reiniciar los clips. Si quieres que el chaquetón se vea caer o quedar en el muelle, duplica esas piezas al inicio de su caída y anímalas como utilería separada. El largo del faldón pide revisar los planos de zancada amplia de Muergo con chaquetón; quítalo antes de la preparación del salto. Comprueba también contacto, manos y moneda en las tomas específicas, y la silueta justo antes del morph. La niña del presente no se incluye.

Los cinco archivos validan sin errores ni avisos del validador glTF. Se importaron en Godot 4.7 y se comprobaron nombres y pivotes. `pivotes.json` del paquete conserva las posiciones numéricas de referencia. El vestuario se inspira en [*Sotileza*, capítulo II](https://www.cervantesvirtual.com/obra-visor/sotileza--0/html/fedc7bb6-82b1-11df-acc7-002185ce6064_1.html); los colores, el chaleco de Andrés y la ropa del raquero anónimo son decisiones artísticas.

## Fuentes editables

Descomprime [`epoca-fuentes.zip`](epoca-fuentes.zip), ejecuta `npm install` y `npm run export`. La versión de Three.js está fijada en `package.json`. `body-epoca.js` contiene la geometría paramétrica y `reparto.json` las bases de los tres actores; el personaje del noray vuelve a usar la base de Muergo. Los cinco GLB salen en `export/` con sus nombres cortos. Se comprobó que sus bytes coinciden con los GLB de esta entrega.
