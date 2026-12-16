# Los raqueros

**Santander Stories: Años atrás · ~1:30 · Guion de trabajo; vídeo sin rodar.**

Rodaje actual en el Muelle de Calderón, entre el Palacete del Embarcadero y Puertochico. El paseo está ajustado y probado en juego. Las figuras se pueden ocultar y volver a activar sin mover el suelo ni la cámara. Falta preparar y filmar a los chavales, el puerto de época que salga en cuadro y los peatones de hoy.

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

## Preparación del plano final

1. En la toma antigua, pulsa F10 o llama a `WorldManager.set_story_group_visible("raqueros_bronces", false)`. Se oculta el grupo de bronces, incluida su colisión. Espera un paso físico antes de mover un personaje.
2. Guarda posición, orientación y campo de visión. Marca las cuatro poses con las del monumento y prueba luz y encuadre. Aparta del plano o disimula en montaje lo moderno que se vea en la toma antigua.
3. Con la cámara fija, llama al mismo control con `true` y graba el plano actual. La transformación, los peatones y el cambio de color son parte del rodaje y montaje pendientes; el control de escena no los genera.
4. [Instrucciones de Godot, referencias de pavimento y pruebas](../../LOS_RAQUEROS.md).

**Fuentes:** [*Sotileza*, capítulo II (Biblioteca Virtual Miguel de Cervantes)](https://www.cervantesvirtual.com/obra-visor/sotileza--0/html/fedc7bb6-82b1-11df-acc7-002185ce6064_1.html) para la moneda y los personajes, que son literatura. [Ruta raquera (Turismo de Santander)](https://turismo.santander.es/que-hacer/paseos-por-santander/ruta-raquera) para la costumbre y el monumento. El encuentro de la niña con la estatua y la transformación son propuestas de puesta en escena.
