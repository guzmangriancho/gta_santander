# Santander Stories · Animaciones reutilizables

Descarga [el paquete de animaciones](animaciones-base.zip). Prueba de movimiento aprobada para la base adulta. Este paquete no modifica el andar base aprobado, no sustituye los modelos de rodaje y no incluye animación facial ni diálogo.

## Archivos

- `export/`: siete GLB, uno por cada cuerpo. Cada archivo contiene un personaje de referencia con camiseta, chinos y zapatillas y cuatro clips de 16 pivotes. Usa el GLB correspondiente al cuerpo: trasladar las pistas de posición a otro tamaño sin recalcularlas puede mover los pies o hacer flotar al personaje.
- Fuentes editables: `gestos.mjs`, `modelos.mjs`, `export.mjs`, copia de los archivos base y dependencias locales de Three para el cálculo. Node requiere además las dependencias de `package.json`. La copia de `body.js` no está modificada. La exportación infantil aplica aparte una corrección de interpolación debajo del primer punto de la tabla de altura; afecta a la suela, no al ciclo de andar publicado.
- `export/contactos.json`: plano del asiento de prueba por cuerpo y puntos de tobillo para la secuencia de sentarse. Medidas en metros, suelo Y=0, frente +Z y origen en el personaje.

## Cómo usar los clips

| Clip | Duración | Uso |
|---|---:|---|
| `sentarse` | 2,62 s | Colocar al actor delante del asiento y reproducir una vez. |
| `sentado` | 4,16 s | Respiración y peso sentado. Se puede activar el bucle lineal en Godot. |
| `levantarse` | 2,45 s | Reproducir una vez después de terminar el bucle o mezclar desde la pose equivalente. |
| `hablar` | 7,10 s | Gestos corporales de conversación de pie. Se puede activar el bucle lineal en Godot. No mueve los labios. |

Alinea el borde delantero y la altura con `bench.front` y `bench.top`. La prueba usa un banco sin respaldo y ajustado a cada cuerpo (adultos, 30–47 cm; niños, 22 cm aprox.). No estires los clips para que encajen en una silla distinta: recalibra la pose y la cinemática si la altura o la forma no coinciden. Antes de rodar, revisa el contacto continuo, la ropa elegida, el respaldo si existe y la entrada desde el andar. No se ha probado la combinación de todos los vestuarios del proyecto ni los enlaces con animaciones específicas de historias. Los bucles son corporales y no llevan audio.

## Repetir las comprobaciones

Con Node, `npm ci` y `npm run exportar`. `npm run validar` revisa el asiento y la validez de los GLB. El contacto se mide contra la superficie del banco durante la bajada, reposo y subida, muestreado a 60 Hz sobre los triángulos de la malla. Los siete modelos se comprobaron en Godot 4.7. Para repetirlo, ejecuta `godot --headless --path . --script qa-godot.gd` desde este directorio.
