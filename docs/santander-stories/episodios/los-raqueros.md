# Los raqueros

**Santander Stories: Años atrás · ~1:30 · Borrador completo en revisión privada; no publicado.**

Todo el rodaje se sitúa en el Muelle de Calderón y las mismas manzanas del paseo entre el Palacete del Embarcadero y Puertochico. El zoom sitúa e identifica ese mismo lugar desde más alto. El paseo está ajustado y probado en juego. Las figuras se pueden ocultar y volver a activar sin mover el suelo ni la cámara. Los tiempos del guion son orientativos, no marcas del máster.

## Guion de trabajo

**0:00 · Un salto que nunca acaba.** La voz entra antes del título. Subimos sobre la bahía, retroceden los años y entramos en el puerto del siglo XIX con filtro de época.

> Entre el Embarcadero y Puertochico hay un chaval que lleva años a punto de tirarse al agua. Pero antes de llegar a él, vamos a bajar a por una moneda que se quedó debajo de una piedra. La historia la cuenta Pereda en *Sotileza*.

**0:18 · Debajo de la piedra.** Seguimos la moneda envuelta en papel blanco.

> Sula le pide a Andrés que tire la moneda. Dice que se la saca de un cole. La moneda cae dando tumbos y acaba debajo de una piedra grande. Sula, que hace un segundo tenía tanta prisa, ahora se lo piensa. ¿Y si hay un pulpo ahí abajo?

**0:40 · Muergo se tira.** El ruido del puerto se apaga. Desde el muelle se ven las burbujas.

> Muergo se quita el chaquetón y se tira de cabeza. Abajo mueve la piedra y sale el papel. Y cuando saca la cabeza, no levanta la mano para enseñarles la moneda. La trae entre los dientes.

**1:00 · Los raqueros, de verdad.** Unos chavales siguen con la mirada la mano de otro viajero.

> Muergo y Sula son personajes de Pereda. Los raqueros sí existieron: eran críos pobres que se tiraban a por las monedas que les echaban desde los barcos. Para el que miraba desde arriba, el salto duraba un segundo. Y en el Muelle de Calderón aún puedes ver a uno justo en ese segundo.

**1:22 · El paseo de hoy.** El chaval se inclina para saltar. Se queda inmóvil y los cuatro se vuelven de bronce. Sin mover la cámara, vuelven el color y el año actual. Pasa gente. Una niña se para junto al raquero y mira hacia donde habría caído. Dos segundos de sonido del paseo. Corte sin voz.

## Decisiones de rodaje y montaje

- **Guion y voz.** Conserva las frases y la voz del narrador. Las únicas réplicas añadidas son Sula, «¡Anda, Andrés, echa la perra!», antes de que Andrés suelte la moneda, y Muergo, «Sujétame el chaquetón. Al pulpo ya le pediré permiso», después de la pregunta del narrador. Deja sitio a cada réplica en la mezcla, con su gesto y subtítulo. En «tenía tanta prisa, ahora se lo piensa» se oye la frase seguida y Sula sigue moviéndose. Cierre con ambiente del paseo, sin voz añadida; no se ha decidido otro outro.
- **Entrada y vuelta.** Conserva la pausa y el fundido de 1885, fecha de publicación de *Sotileza*. El cuadro aéreo que se colaba a 4,10 s en un borrador se corrigió en el empalme de fps; vuelve a revisar el paso en la exportación final. El tratamiento de época cubre la narración, las réplicas y el fondo submarino. La retirada gradual empieza en la vuelta efectiva a 2026, en el mismo plano, no varios segundos antes. V12 la probó en algo más de tres segundos.
- **Actores, prendas y moneda.** Conserva el andar actual: se compararon variantes y se decidió no aplicarlas. Usa el vestuario de época aprobado y la variante sin chaquetón en el agua. El papel cae por un hueco físico, se asienta visible bajo la roca y Muergo lo recoge del mismo sitio; tiene que verse sin que la cámara atraviese a Muergo ni a la roca. Al emerger, la moneda sigue mordida y reconocible. Elimina cruces de prendas en el pecho y remates al andar; en el borrador se sustituyó la gabardina clara que todavía cruzaba el faldón por una chaqueta corta de pana aprobada.
- **Paseo y bronces.** El reparto ya es variado en la época antigua. Pasan las mismas personas, con la misma ruta y movimiento, de 1885 a 2026; se cambia su ropa, no su identidad. No se atraviesan y su actividad sigue en el mismo paseo. Mantén el encuadre fijo al pasar los cuatro cuerpos a los [bronces V2 del juego](https://github.com/guzmangriancho/gta_santander/commit/5163a6ba3850ffc78c41447abd10fdb1d837a27c). No regeneres ese modelo con el script del monumento original, que no reproduce V2.

## Comprobación de tejados y cierre del borrador

- El [generador geométrico ya está en `main`](https://github.com/guzmangriancho/gta_santander/commit/e226cc46ab678a3c839de6dff44a1cc2b87e623f), trasladado desde la [implementación de la rama de edificios](https://github.com/guzmangriancho/gta_santander/commit/c98ccbc97f26e23e560ea157418ae61168e23f90) sin fusionar el resto. Probado en Godot con el flujo normal de teselas. Tiene cubiertas planas, a dos y cuatro aguas y con faldones; no es solo el sistema de texturas GTAB.
- En V12 se comprobó material, no la geometría de la rama. Para el siguiente corte, reproducir las mismas formas que en el juego en el zoom y en los planos de calle del mismo muelle donde se vean. El registro y la comparación de cámara prueban el montaje de `AutoRoofs`; todavía hay que comprobar la silueta en el MP4 completo con esos planos.
- Antes del visto bueno, revisar en ese MP4 tejados, fachadas y contador, continuidad y retirada gradual del filtro, moneda, capas de ropa y peatones, las dos réplicas, audio y andar sin cambios no aprobados. Confirmar corte y portada por separado; entrega privada no equivale a publicación.

## Preparación del plano final

1. En la toma antigua, pulsa F10 o llama a `WorldManager.set_story_group_visible("raqueros_bronces", false)`. Se oculta el grupo de bronces, incluida su colisión. Espera un paso físico antes de mover un personaje.
2. Guarda posición, orientación y campo de visión. Marca las cuatro poses con las del monumento y prueba luz y encuadre. Aparta del plano o disimula en montaje lo moderno que se vea en la toma antigua.
3. Con la cámara fija, llama al mismo control con `true` y graba el plano actual. El control de escena no genera la transformación, los peatones ni el cambio de color: son pistas del rodaje y montaje.
4. [Instrucciones de Godot, referencias de pavimento y pruebas](../../LOS_RAQUEROS.md).

**Fuentes:** [*Sotileza*, capítulo II (Biblioteca Virtual Miguel de Cervantes)](https://www.cervantesvirtual.com/obra-visor/sotileza--0/html/fedc7bb6-82b1-11df-acc7-002185ce6064_1.html) para la moneda y los personajes, que son literatura. [Ruta raquera (Turismo de Santander)](https://turismo.santander.es/que-hacer/paseos-por-santander/ruta-raquera) para la costumbre y el monumento. El encuentro de la niña con la estatua y la transformación son propuestas de puesta en escena.
