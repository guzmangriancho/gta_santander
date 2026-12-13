# Empalme norte entre los Jardines de Pereda y la acera de la carretera

La acera compilada terminaba antes del paseo del jardín. Se añade una franja
transitable de baldosa, con su colisión, entre ambas geometrías. No se toca
la calzada, la hierba del jardín, la colocación de los árboles, el túnel ni el paseo
azul original. La intervención va de X −367 a −143 m en el frente del jardín.
La franja ocupa 188,78 m² y se recorta contra las huellas de las mallas de calzada
y césped. El trazado existente se cotejó con PNOA / IGN-SCNE (véase
`datos_reales/manifest.json`). No se altera el cruce ni la curva de los extremos.

Regeneración: `python pipeline/pilots/pereda_empalme_acera.py` desde la raíz,
con Shapely >= 2.1 y las dependencias de los pilotos. La franja une la altura
superior de la acera compilada (GTAR) con la del paseo del jardín (GLB).

`PeredaSmokeTest.gd` prueba seis cortes transversales, 21 muestras por corte,
sin aceptar impactos sobre el terreno por debajo de la franja. En la base
faltaban 28 muestras; con el empalme las 126 tienen suelo transitable. Mayor
salto entre muestras contiguas: 1,76 cm. El controlador del jugador cruza en
ambos sentidos. Se mantienen mirador, escalera, muelle, puente y recarga de
colisiones. `PaseoPeredaRevisionCapture.gd` fija la cámara de la comparativa:
`pie -305 48` y `oblicua -270 43`.
