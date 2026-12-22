# Preset de cámara · Grúa de Piedra v3

Para rodar episodios, prepara primero los [datos de ciudad completa](MAPA_COMPLETO.md). El módulo de horizonte comprueba que no falten teselas antes de capturar.

Se guardó el efecto de la prueba de diez segundos compartida el 16 de diciembre de 2026. No se ha reconstruido a ojo: la captura y el montaje vienen de la receta original. La reproducción horizontal con los siete fotogramas originales ha resultado idéntica byte a byte al máster local de la prueba. En otra versión de Godot, otro mapa o con capturas nuevas, el contenido de la imagen cambia; la plantilla conserva los tiempos y el tratamiento.

## Usarlo desde el proyecto

Con Godot 4 y FFmpeg disponibles, ejecuta desde la raíz del repositorio:

```sh
export CAPTURE_DIR="$PWD/rodaje-grua-fotogramas"
export STORIES_PRESET="$PWD/docs/santander-stories/zoom/grua.json"
godot --path game --rendering-method gl_compatibility \
  --script "$PWD/docs/santander-stories/zoom/CapturaZoom.gd"
python3 docs/santander-stories/zoom/montar_zoom.py "$CAPTURE_DIR" /tmp/grua-v3.mp4
```

Godot guarda `k1` a `k4` (bahía, dos escalas intermedias, lugar) y `L0`, `L3`, `L6` (llegada al personaje). Si ya existe un PNG, lo conserva para poder repetir solo una parte. Usa una carpeta nueva para cambiar de sitio. También puedes dar al montador siete encuadres propios con esos nombres. Para un episodio vertical captura con `VERTICAL=1` y monta con `--vertical`. El máster de referencia es horizontal; revisa en vertical que los cuatro puntos aterricen bien en el personaje.

En un episodio encadenado, usa de arranque el último fotograma exacto del máster anterior: archiva su PNG sin pérdida, comprueba que es el mismo archivo por SHA-256 y úsalo como primer cuadro de la línea de tiempo, sin recortar, recolorear ni añadir capas encima. Después sube por escalones y baja al nuevo lugar. El montaje de ejemplo es una plantilla de ritmo; no genera ese fotograma por ti.

Para otro lugar, copia `grua.json`, ajusta `foco_xyz` a los pies del personaje en coordenadas del mundo y `giro_camara_grados` para girar el eje de todos los planos. `giro_personaje_grados` cambia hacia dónde mira el figurante de prueba. Para unir lugares A y B, captura cada uno por separado: `--tramo salida` en A y `--tramo entrada` en B. Si el corte alto necesita coincidir exactamente, usa el mismo encuadre `k1` en ambos juegos de PNG. `--tramo completo` conserva el ritmo del ensayo y sus entradas y salidas a negro; los tramos sueltos no las añaden. Para un personaje definitivo, se pueden sustituir los PNG de la llegada por los del plano de vídeo.

## Qué conserva

- 30 fps. Bajada con escalas sucesivas y saltos de zoom de 0,25 s en 1,10 / 1,55 / 2,00 / 2,55 s. En el centro de la prueba se mantiene la llegada al personaje.
- A partir de 6,10 s en la prueba, salida de cerca a lejos: **cortes**, no fundidos entre las escalas. Cada salto abre el encuadre durante seis fotogramas; solo los tres primeros llevan desenfoque gaussiano. No inviertas toda la bajada: aquella prueba agrandaba el personaje hasta tapar el cuadro.
- La salida completa dura 10 s, sin audio. Voz, música, sonido ambiente, contador de años, filtro histórico y personajes finales van en el episodio, no en este preset. No hay una conversión automática de época ni una cámara ya animada en una escena del juego.

Referencia para comparar: 1280×720, 300 fotogramas, SHA-256 `b2bcc28bfd24832544b3e812ff2094925ea5df05b489bb9a2e83f6694137eae0` del máster local. El vídeo de prueba se compartió aparte; no se incluye como binario en el repositorio.
