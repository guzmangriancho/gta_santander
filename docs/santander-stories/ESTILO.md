# Estilo de los vídeos

## Lo que comparten las dos series

- Vídeo vertical narrado de alrededor de **1:30**. Es una referencia, no una duración que haya que rellenar. Leer la voz en alto y cronometrarla con las pausas.
- La primera frase va antes de la cabecera: una acción, un detalle que sorprenda o una pregunta que solo ese sitio pueda contestar. No empezar explicando el formato ni la historia de la ciudad.
- Que el sitio se reconozca por algo concreto: una esquina, una distancia, el ruido del paseo, un banco, la forma de un muelle. Dedicar el trabajo de mapa a lo que entra en plano.
- Voz en castellano natural, que lleve la historia. Dejar respirar uno o dos momentos con sonido del lugar. Subtítulos que no tapen la acción ni el contador.

## Firma de cámara y tiempo

1. **Subir.** El primer fotograma del zoom encadenado es el último fotograma exacto del máster del episodio anterior. Reutiliza el mismo archivo sin volver a rodarlo ni cambiarlo. La cámara sube a saltos hasta abrir la vista de Santander y baja al nuevo lugar.
2. **Bajar.** Caer a un lugar y a un personaje, por escalones de escala, como un cambio de personaje. No convertir el ensayo de diez segundos en una cabecera obligatoria. El gancho ya debe estar sonando.
3. **Mostrar la época.** Cuando vamos al pasado, el año grande centrado retrocede uno a uno: avanza despacio al principio, acelera y frena al llegar. El filtro entra antes de aterrizar. Si el año de la historia no consta, usa una ambientación claramente aproximada o un rótulo de época. La cifra final se queda legible unos segundos; cifra y rótulo se funden juntos mientras la cámara sigue su movimiento. Retíralos antes de tapar la acción.
4. **Volver.** El último plano recupera poco a poco el color y el ambiente actuales. En Los raqueros, el mismo encuadre conserva las cuatro poses y transforma los cuerpos en bronces. Los peatones llevan trayectorias continuas y no aparecen en mitad del plano. Deja respirar el final sin voz, con sonido ambiente y movimiento: gaviotas, gente a pie o en bici, o la luz girando en Cabo Mayor. No cierres con un plano quieto y vacío. Guarda el último fotograma para enlazar el siguiente.

El [zoom v3](zoom/README.md) guarda el montaje original. El contador, el filtro de época, los rótulos, las voces y el sonido se añaden por historia; no están hechos en el preset.

## Tipografía del contador y subtítulos

- Contador grande y centrado en **P052 Bold**, marfil. Guarda al menos un fotograma efectivo por año. En Los raqueros, mantén **1885** unos dos segundos al terminar el retroceso y funde la cifra y su rótulo juntos durante unos 0,7 s, sin interrumpir el movimiento. El rótulo identifica 1885 como el año de publicación de *Sotileza*, no como fecha exacta de la acción.
- Subtítulos en **Noto Sans Display Bold**, marfil y con contorno fino. Fijos justo por encima del nombre de la cuenta en Instagram, sin quedar detrás de su interfaz. Comprueba el máster en una vista previa de Reel en móvil: no basta con revisar el vídeo sin interfaz. En esa línea, solo pasa a dorado la palabra que está sonando, sin recuadro, desplazamiento ni cambio de tamaño. En las pausas no se resalta nada. Ajusta las entradas al audio real palabra por palabra y revísalas a velocidad normal. No repartas el resaltado a intervalos iguales.

## Créditos e imágenes en pantalla

- Pon los créditos necesarios durante el zoom, abajo del todo, lo más cerca del borde posible sin cortar letras. Texto blanco fino (Noto Sans Display Regular), sin contorno negro, sombra ni recuadro. No los subas a la franja de subtítulos. Si no se leen sobre el fondo, ajusta el plano o el momento, no añadas un borde.
- No insertes gráficos explicativos ni rótulos que explican lo evidente, como «llave ilustrativa». Si cuentas cómo una carretera se convirtió en paseo, enseña el lugar desde arriba. Usa encuadres del mapa en vez de esquemas, mapas dibujados con flechas o comparativas en pantalla. El contador, los subtítulos y los créditos se mantienen. Cada plano debe ser un render propio del mapa. Las fotos, los mapas y los vídeos externos son referencias de trabajo; no se insertan en el episodio, aunque tengan licencia.

## Rodar en el mapa, no grabar una partida

El mapa de Godot es el plató. Rueda todos los planos de mapa en Forward+ con la luz mejorada del juego (`SantanderDaylight`), el césped original y las playas, rocas y materiales del terreno nativo. No uses un cielo ni una luz provisional de previsualización en el render final. Coloca al personaje y dirige la acción con pistas separadas para el cuerpo, los objetos (por ejemplo, la moneda) y la cámara. Así puedes cambiar el momento del salto o repetirlo desde otro ángulo sin volver a interpretar el salto con los controles del juego. El personaje no tiene que ser jugable. Anima para el plano la salida del agua, el gesto con la moneda y la pose que casa con el bronce.

Consulta el [manual de rodaje y montaje](RODAJE.md) para planificar planos, controlar articulaciones y contactos, rodar en las fachadas generadas y unir épocas sin saltos. La [guía de portadas](THUMBNAILS.md) define el flujo desde la captura del motor. Para los conjuntos aprobados de Los raqueros, consulta la [guía técnica del vestuario de época](../../fuentes_assets/santander_stories/raqueros/vestuario-epoca.md).

## Antes de dar por cerrado un vídeo

- Confirma hechos y fuentes; si varias discrepan, no fuerces una fecha, una cifra ni una causa. Si es una leyenda, di "según la leyenda"; si es una novela, nómbrala. No presentes una recreación como prueba de algo que ocurrió.
- Revisa de principio a fin en vertical, con y sin sonido. La bajada no debe ocultar el gancho; los saltos no deben confundirse con un fundido al subir.
- Comprueba que la cámara no corta al personaje, que al cambiar de época sigue en el mismo sitio y que la primera y la última vista pueden enlazar si hace falta.
- Guarda guion, anclas y parámetros de cámara, versión del mapa usada y enlace al máster. En el índice, separa prueba, rodaje, vídeo terminado y publicación.
