# Café Bar El Faro y explanada de Cabo Mayor

Revisión exterior actual, 19 de diciembre de 2026. No modifica los edificios ni la torre del Centro de Arte del Faro. El bar pertenece a la zona `sardinero/cabo_mayor`: su ancla es X 795,850 / Z −3096,730 en `c_30_18`; el aparcamiento y la explanada alcanzan `c_31_18`. Oriente y escala: 1 m por unidad, +X este, −Z norte.

## Qué se modeló

- Pabellón de una planta en la huella catastral `000100500VP31F` (OSM `way/964874850`), con porche acristalado de carpintería clara, cuerpos principal y auxiliar, cubierta plana cálida, alero claro, bandas de vidrio, rótulos y algunas piezas visibles desde el exterior. Sustituye 48 triángulos del volumen genérico de `c_30_18`; se excluyen sus paños automáticos y se conserva la construcción vecina `000100600VP31F` junto al aparcamiento. El local no es un interior jugable.
- Terraza en la plataforma que rodea el pabellón, con 26 mesas, sillas tubulares, sombrillas en parte abiertas, murete de celosía blanca con pilastras, huecos peatonales y remates de aparcamiento. El dibujo del cierre se limita a los tramos visibles del lado del aparcamiento; mobiliario y alturas de detalle son aproximaciones de escala, no un inventario actual.
- El estacionamiento y la explanada se trazan en un atlas local sobre la malla de terreno real. No se instala un plano de calzada ni una segunda colisión de suelo; tampoco se sustituyen GTAR, GTAP, rampas, bordillos, accesos o el relieve. Las guías de plaza son discretas y aproximadas donde los coches tapan el trazado fotográfico. El tono del aparcamiento se integra con el asfalto real del juego, que es más oscuro que la ortofoto. No se recreó el tráfico estacionado de la fotografía.
- La senda peatonal existente cruza la terraza y mantiene el bordillo original en la parte norte. El paso comprobado llega por la propia senda, no subiendo de frente ese bordillo desde la franja baja. El hueco sur une aparcamiento y terraza en ambos sentidos.

## Fuentes y registro

- [Catastro INSPIRE](https://www.catastro.hacienda.gob.es/webinspire/index.html), parte 1 de `000100500VP31F` del mapa base: planta del pabellón y del anexo, no altura real de cubierta ni aspecto. [OSM 964874850](https://www.openstreetmap.org/way/964874850) confirma el nombre, el uso y una planta.
- [IGN / PNOA Máxima Actualidad](https://pnoa.ign.es/pnoa-imagen/ortofotos-pnoa-maxima-actualidad) y [servicio WMS](https://www.ign.es/wms-inspire/pnoa-ma?request=GetCapabilities&service=WMS). Ortofoto consultada el 19/12/2026, ETRS89 / UTM 30N: BBOX 435900,4815370,436210,4815650, a 0,20 m/px. Trazado de terraza, aparcamiento, uniones y cubierta; la fecha puntual del vuelo no se da por confirmada. © IGN/SCNE, CC BY 4.0.
- [Ortofoto del Gobierno de Cantabria](https://geoservicios.cantabria.es/inspire/rest/services/Ortofoto_2026/MapServer), segundo contraste de bordes, coches, accesos y parcela auxiliar. El nombre del servicio dice 2026, pero su descripción dice PNOA 2023; no se fecha la toma por ese metadato contradictorio.
- [Satélite de Google Maps](https://www.google.com/maps/@43.4900165,-3.7916615,156m/data=!3m1!1e3), consultado el 19/12/2026, confirma la disposición relativa de terraza, aparcamiento, carretera y faro, así como el tono cálido de la cubierta en esa imagen. No se reutiliza la imagen en el juego ni en las pruebas publicadas.
- [Fotos a pie de Minube](https://www.minube.com/rincon/cafe-bar-faro-de-cabo-mayor-a881551), distintas esquinas: alero plano, perfilería, distribución del vidrio, sillas y cierre calado. [El Español, julio de 2024](https://www.elespanol.com/cocinillas/restaurantes/terraza-vistas-mar-santander-probaras-mejores-rabas-cantabria-deliciosas-crujientes/867413684_0.html) incluye una foto de la terraza hacia el mar, no la fachada. [Diario Alerta, noviembre de 2025](https://www.eldiarioalerta.com/articulo/santander/mejor-atardecer-santander-veras-terraza-bar/20251106030000575075.html) confirma la relación del bar con la terraza y el aparcamiento. Detalles inferidos: cota del alero, limpieza del rótulo, tono de la cubierta, profundidad de sombras y colocación del mobiliario.

## Regeneración, control y rodaje

`python pipeline/landmarks/cafe_bar_faro.py` genera los cuatro GLB, el PNG fuente del rótulo y la máscara de pavimento (vector dibujado, no ortofoto). La eliminación de los triángulos genéricos es idempotente. Luego `python pipeline/sync_game_assets.py` y abre/importa `game/` en Godot. Los acabados planos y el vidrio semitransparente se asignan en la fuente; el rótulo GLB embebe solo una copia del PNG canónico. La máscara no depende del recorte experimental de atlas del equipo de rodaje.

```sh
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CafeBarFaroSmokeTest.gd
godot --headless --path game --script res://scripts/tests/LandmarkFacadeAudit.gd
```

Se comprobaron identificadores de colisión, instancias únicas, exclusión del bar y control con el vecino, tres rutas de peatón en ambos sentidos, F1/F5 y descarga/recarga de teselas. Revisión a escala en Compatibility con cielo y sol del juego: ortográfica vertical y dos lados a pie de suelo. Control adicional en Forward+ Vulkan/llvmpipe a 540 × 360, con césped, caliza, cielo, murete, vidrio y sombra en escena; no es una certificación del lote de vídeo 1080.

EP08 debe mantener cargadas `c_30_18` y `c_31_18` si usa una lista de teselas. Revisar especialmente la llegada y el cierre del faro. No es necesario mover la torre, caminos o cámaras existentes. Si se necesita una vista de campo del bar, la comprobación desde el aparcamiento usa ojo (829; 63,8; −3114) y objetivo (792; 64,25; −3098), FOV vertical 61°.
