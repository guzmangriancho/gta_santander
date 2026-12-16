# Peña Cabarga y agua de la bahía

El fondo de Peña Cabarga conserva la misma malla MDT25: solo cambia su albedo.
La ortofoto está georreferenciada sobre la rejilla visual de fondo. No añade
terreno jugable, colisión, carreteras ni teselas. Textura de 1536 × 808, con
mipmaps y compresión de GPU. La pequeña corrección de color levanta las sombras
que ya trae la fotografía para no duplicarlas con la luz del juego.

**Foto:** PNOA máxima actualidad, Sistema Cartográfico Nacional / IGN,
[servicio WMS](https://www.ign.es/wms-inspire/pnoa-ma), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Capa `OI.OrthoimageCoverage`, EPSG:25830, extensión
`427550,4798600,448450,4809600`, origen de la imagen al norte. Se solicitó una
imagen JPEG de 2048 × 1078. La textura derivada incluye reescalado, mipmaps y
ajuste de color; `pipeline/pilots/bahia_materials.py` reproduce el albedo y
la textura procedural de pendientes de 256 × 256.

El agua mantiene su malla, nivel, recortes y máscaras de espuma. La onda
animada usa una sola muestra de pendientes cerca de la cámara. Se desvanece
con la distancia y con el mip para evitar parpadeo al ras. Lejos no se consulta
la textura de pendientes. La modalidad Lite acorta el alcance de ese detalle y
no carga las máscaras de espuma. No usa reflejos de pantalla, pasadas de
refracción ni desplazamiento de vértices.

## Prueba reproducible del material de agua

```sh
git show 8052a00d:game/shaders/magdalena_foam.gdshader > /tmp/agua-anterior.gdshader
BASE_WATER=/tmp/agua-anterior.gdshader godot --path game --script res://scripts/tests/BayWaterBench.gd
```

La prueba mide 60 fotogramas por variante a 768 × 432 en una escena dominada
por agua. Las cifras son para el material en esa prueba, no prometen el FPS
del juego completo. En llvmpipe/Forward+, la mediana pasó de 81.53 a 85.02 ms
y el p95 de 87.94 a 88.35 ms. En Compatibility pasó de 21.51 a 23.77 ms
(p95: 22.62 a 25.08 ms). No se cambió el mapa ni la física del agua.
