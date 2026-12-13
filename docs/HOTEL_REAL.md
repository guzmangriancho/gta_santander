# Hotel Real de Santander

Recreación exterior del edificio principal en L y las galerías adosadas. La cúpula, el remate escalonado, los balcones de hierro, las buhardillas y las terrazas hacen de referencia tanto desde el patio de llegada como desde el lado de la bahía. El edificio no tiene interior explorable. Escudos y detalles de la galería se simplificaron. Casa Pardo, edificios de servicio separados y el terreno quedan intactos.

## Referencias

- [Eurostars, centenario](https://www.eurostarscultura.com/centenario-eurostars-hotel-real-santander/): postal histórica de levante con arcos, balcones, cúpula y remate escalonado.
- [Hotel Real, imágenes de Wikimedia Commons](https://commons.wikimedia.org/wiki/Category:Eurostars_Hotel_Real_Santander): patio, levante y vista desde la bahía. Vistas a pie de calle en Google Street View desde Pérez Galdós y el entorno, y satélite como referencia de implantación. En la comparativa se usa PNOA / IGN-SCNE, CC BY 4.0, EPSG:25830, BBOX `436624,4812730,436848,4812954`; norte arriba en ambas vistas aéreas.

## Causas y soluciones

- Una caja que abarcaba toda la planta catastral invadía la circulación existente y tapaba el patio. Se separó el ala norte del volumen largo del jardín y se retranquearon el extremo oeste y los vuelos de las buhardillas y balcones junto al acceso. Holguras finales frente a las mallas GTAR y GTAP, incluida la proyección de las caras verticales y enterradas: 0,299 m para las mallas del edificio y 0,340 m para sus colisiones. Vegetación de jardín decorativa, sin colisión ni capas de pavimento. Se mantuvo el terreno base.
- Se retiraron 2405 triángulos GTAB en el bloque `c_32_12`. Los triángulos deben estar completos en la huella del Hotel Real, con selección de grupos y cotas para separar los faldones vecinos. Solo se desactivan fachadas automáticas de las partes sustituidas de `6730039VP3163B`: 1, 12–15, 19, 20 y 22–49. Se conservan las construcciones auxiliares.
- La primera captura mostraba chimeneas flotantes y parpadeo en las ventanas. Las chimeneas se anclaron a las cubiertas de las dos alas, se separaron las caras de vidrio de las cajas de las buhardillas y se ajustó el plano próximo de la cámara lejana para aumentar la precisión de profundidad. Se repitieron las vistas de patio, jardín y bahía tras corregirlos.

## Validación y ejecución

- Cuatro recorridos originales a pie, desde Pérez Galdós, por el patio de llegada, por el este y por el camino del jardín, ida y vuelta. Control y versión final dan los mismos resultados y fotogramas en las ocho pasadas, sin saltos. Carreteras, caminos, terreno y grafos idénticos byte a byte.
- F1 oculta y repone el conjunto, con sus cuatro vistas idénticas píxel a píxel al control con F1. F5 y descarga/recarga del bloque dejan una instancia del hotel. Colisiones de la cubierta y galería bajo `hotel_real_recinto`.
- `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/hotel_real.py`. Añadir `--trim-native` solo para una copia de GTAB original. `python pipeline/sync_game_assets.py --mode link`. Pruebas `HotelRealSmokeTest.gd` y `HotelRealCapture.gd` en Godot 4.6.1.
