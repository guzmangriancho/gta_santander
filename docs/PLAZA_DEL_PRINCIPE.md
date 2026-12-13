# Plaza del Príncipe y refugio Mariana Pineda

Se recrea el acceso exterior, con cubierta curva, vidrio, reja de rombos y pasamanos. La reja está cerrada: no hay túnel ni interior jugable. Se sustituye el quiosco entero, parcela `5127802VP3152E`, y se añaden árboles, bolardos y farolas junto al borde peatonal. Los edificios colindantes conservan sus fachadas de origen. El arco de conexión con Porticada es el ya publicado en esa zona, sin duplicar la bóveda ni su colisión.

## Calles originales

El primer prototipo cubría dos viales con losas y añadía una bóveda sobre la ya publicada. Se descartaron esas mallas. Sin la capa de losas, el primer encaje del refugio y el quiosco invadía la calzada original. Se desplazaron respectivamente unos 1,28 m y 0,65 m hacia el lado peatonal, conservando su orientación y relación entre sí. El generador contrasta sus cajas envolventes con los triángulos de calzada nativa GTAR, no solo con los ejes OSM: quedan 0,28 m y 0,40 m libres respectivamente. Se retiraron las tapas decorativas que quedaban sobre el asfalto y se recolocó el mobiliario. Se conserva la diferencia visual entre el asfalto del juego y el adoquín real.

## Referencias

- [Turismo Santander: Refugio Antiaéreo Mariana Pineda](https://turismo.santander.es/refugio-antiaereo).
- [TUR4all: acceso y fotos](https://www.tur4all.com/resources/refugio-antiaereo-de-la-guerra-civil), cubierta y reja.
- Google Maps: referencias de trabajo y dos posiciones de Street View de agosto de 2025 (`zg5ZDR3lJbyZ0TgAw8jHyA` y `vRqbhFM9pGSz8iJtMNm5xQ`), no redistribuidas.
- Ortofoto PNOA (IGN / SCNE, CC BY 4.0): EPSG:25830, `434792,4812436,434872,4812516`, 80 × 80 m, norte arriba. Centro en el juego: `(-360,-36)`.

## Regeneración y pruebas

`python pipeline/landmarks/principe_refugio.py` (NumPy, Pillow y Shapely 2.1+) genera los GLB y registros. Sustituye únicamente 18 triángulos nativos atribuibles al quiosco, o cero si el recorte ya está aplicado. No modifica terreno, calzadas, marcas, suelo peatonal ni el controlador.

Después de sincronizar los assets e importar, `PrincipeSmokeTest.gd` recorre ambos lados del acceso y el arco a Porticada en ambos sentidos. Comprueba el cierre de la reja, la fábrica y la altura libre del arco, el suelo nativo, F1 y la descarga/recarga del chunk sin duplicados. `PrincipeCapture.gd` permite repetir la vista aérea y las vistas a pie de calle, también con `f1`.
