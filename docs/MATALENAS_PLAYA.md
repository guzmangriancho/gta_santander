# Playa de Mataleñas y escalinata

## Fuentes y alcance

- [IGN / SCNE, PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), CC BY 4.0. Ortofotos de 80 m para la escalinata (`436210,4814968,436290,4815048`) y de 320 m para la cala (`436151,4814960,436471,4815280`), EPSG:25830, norte arriba. Se trazaron la arena, las dos bandas de roca y la grada curva; la ortofoto no está en las texturas del juego.
- [Turismo Santander](https://turismo.santander.es/playa-de-matalenas) documenta la cala entre acantilados y más de 150 escalones. [El Tomavistas de Santander](https://eltomavistasdesantander.com/2013/07/29/escalones-hacia-en-la-playa-de-matalenas/) muestra la bajada, el acabado rugoso, el muro de sillería y la barandilla verde; cuenta 156 o 157 peldaños según el lado. Se modelan 156 en el trazado principal y se representa por separado el ramal corto.
- [OSM 88412317](https://www.openstreetmap.org/way/88412317) y conectores 1560098312, 1383763326, 1383763335, 1383763132, 1385367365 y 1385367366, en `c_31_16` y `c_31_17`. Se leen sus vértices de los datos del juego, sin volver a descargar ni simplificar todo el mapa.
- [MDS de Cantabria de 2018–19](https://geoservicios.cantabria.es/inspire/services/MDT/MapServer/WCSServer), capa sin vegetación. En los extremos de la escalinata, las muestras son aproximadamente 32,4 y 4,3 m, frente a 31,3 y 6,9 m del terreno jugable. En media ladera hay diferencias locales. Las cotas de la escalera se ajustan al juego, no se presentan como levantamiento real.

## Construcción y revisión

- Escalera, barandillas, rellanos y sus apoyos de mampostería hasta la roca. La malla de colisión continua sigue las huellas. Se separaron y nivelaron los rellanos de los dos giros inferiores: resolver solo la pendiente del eje dejaba un triángulo interior demasiado empinado al subir. El ramal conserva el acceso libre y un remate elevado que sigue la cota del rellano común.
- Concha de cuatro gradas bajas, arena y rocalla modeladas en el pie de la ladera. La arena usa la triangulación del terreno original para que no asome césped entre las caras. La rocalla es visual, no altera los pasos ni el perfil físico de la cala. Se conserva la línea de agua del juego, que no coincide con la de la ortofoto; no se ha cambiado la marea, la batimetría ni el acantilado entero.
- Se remata la salida enterrando el último borde en la arena. Un primer final a la altura del sendero permitía bajar, pero impedía volver a subir desde la playa; ahora se recorren ambos sentidos sin salto.
- Los GLB de escalera, arena y concha no pisan GTAR. Se conservan las mallas nativas, los senderos, el Faro de Cabo Mayor y sus accesos. Las texturas propias de gravilla, sillería, roca y arena se generan en Python al exportar, sin fotos ni archivos descargados.

## Pruebas

```sh
python pipeline/landmarks/matalenas_playa.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MatalenasPlayaSmokeTest.gd
CAPTURE_DIR=/tmp/matalenas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MatalenasPlayaCapture.gd -- matalenas
```

21 comprobaciones en Godot: escalinata completa, ramal, enlace con la playa y arena nativa en ambos sentidos sin salto; barandilla con colisión, IDs de los dos objetos, F1/F5 y salida y vuelta por streaming. Los dos recorridos sobre arena nativa dan el mismo número de frames en el control sin zona y en el resultado. Seis vistas F1 son idénticas píxel a píxel al control. En las vistas normales se revisaron el acceso alto, los apoyos de los giros, la concha y la cala desde arriba. No se midió rendimiento.
