# Playa de Los Molinucos y su bajada

## Fuentes y alcance

- [IGN / SCNE, PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), CC BY 4.0. Ortofoto de 110 m (`436472,4814802,436582,4814912`, EPSG:25830, norte arriba). Se trazaron los dos filones de roca, los bordes de la arena y las fauces del canal de marea; la ortofoto no está en las texturas del juego.
- [Turismo Santander](https://turismo.santander.es/playa-los-molinucos) describe la cala (unos 25 m de largo por 5 m de media) y advierte de que la senda desaparece con marea alta. Se conserva la línea de agua del juego: la ortofoto se tomó con otra marea y no se simula marea ninguna.
- [OSM 820464430](https://www.openstreetmap.org/way/820464430) y [820464431](https://www.openstreetmap.org/way/820464431), la bajada en escalones desde la senda, en `c_32_16`. Se leen sus seis vértices de los datos del juego, sin volver a descargar ni simplificar todo el mapa.
- Fotos de aficionado de 2010 (blog playacostacan) solo para el carácter de roca, arena y muro; son de hace años y no prueban el estado actual de la orilla.

## Construcción y revisión

- Escalera de 11 peldaños sobre el eje OSM, 1,8 m de paso libre, muros laterales de sillería enterrados en la ladera y barandillas verdes; la colisión es continua siguiendo las huellas. La unión con la senda arriba y la salida a la arena abajo quedan libres de barandilla. El remate empluma hacia la arena nativa en dos tramos.
- El rellano de salida se eleva por encima de la cara final de la rampa peatonal nativa (GTAP): esa cara sobresalía unos 0,17 m sobre el primer rellano y, aunque dejaba bajar, atascaba la vuelta desde la arena. El módulo mide la superficie GTAP alrededor de la esquina y toma su cota como referencia; no se toca la malla nativa.
- Lámina de arena recortada por cada celda real del terreno (origen 1308,-2560, paso 5 m) y alturada desde el plano de las tres esquinas del triángulo de cada celda más 0,025 m. Es la misma idea que en Mataleñas, pero la primera versión usaba la altura bilineal de `ground()` y una retícula desplazada 2-3 m: el motor dibuja cada celda como dos triángulos planos y la bilineal queda hasta ~9 cm por debajo en celdas silla, así que el terreno, que el shader colorea de hierba por altura, atravesaba la lámina en canales verdes. Verificado contra `terrain_mesh.bin`: 651 muestras, peor desviación +0,025 m exactos.
- 37 grupos de roca sobre los dos filones más bolos sueltos en la trasdós, todos fuera de las sendas nativas (contacto GTAP de la cala < 0,5 m², comprobado en la exportación). La roca es visual; no altera los pasos.
- Se conservan el terreno original, el pavimento nativo (que ya allanaba la bajada; la escalera lo recrea escalonado a propósito, como en Mataleñas), el nivel del agua y la senda costera. Las texturas de gravilla, sillería, roca y arena se generan en Python al exportar, sin fotos ni archivos descargados.

## Pruebas

```sh
python pipeline/landmarks/molinucos.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MolinucosSmokeTest.gd
CAPTURE_DIR=/tmp/mol godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MolinucosCapture.gd -- molinucos
```

El smoke test recorre la bajada senda→escalera→arena→orilla y la vuelta completa sin salto (9 marcas por sentido), la senda costera de control en ambos sentidos, y comprueba instancias únicas de bajada y cala, colisión del peldaño con su ID, arena pisoteable sobre el terreno, F1, F5 sin duplicados y salida y vuelta por streaming. Resultado: 0 fallos. En las vistas se revisaron el conjunto aéreo, la bajada, la concha, la ladera y la cala a resolución completa y a tamaño de teléfono contra las capturas base. No se midió rendimiento.
