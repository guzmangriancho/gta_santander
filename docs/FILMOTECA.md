# Filmoteca de Cantabria Mario Camus

Entrada en Bonifaz 6, sobre los frentes de las parcelas `5528103VP3152H` y `5528104VP3152H`, chunk `c_29_12`. Se conservan volumen, cubiertas y colisión de los edificios. Se añadieron la marquesina con once tramos, puertas azul pizarra, rótulo pintado, banderola, taquilla, dos carteleras, acera y un tramo de adoquín. Las puertas quedan cerradas: no hay vestíbulo ni auditorio jugable. Los carteles son originales ficticios, no representan la programación real.

## Cambiar la cartelera

El modelo `filmoteca_fachada.glb` no contiene la gráfica de los carteles. El objeto `filmoteca_carteles` carga `filmoteca_carteles_programacion` por defecto. Para seleccionar la variante `archivo` sin regenerar la fachada:

```sh
python pipeline/landmarks/filmoteca.py --solo-carteles --carteles archivo
```

Para volver al original, ejecutar la misma orden con `--carteles programacion`. El juego lee el cambio al volver a cargar los datos de zona. Ambas variantes fueron comprobadas por separado, incluyendo el montaje, el recorrido a pie por Bonifaz y la descarga y recarga de la zona.

## Generación y referencias

- `python pipeline/landmarks/filmoteca.py` (NumPy, Pillow, Shapely 2.1+ y DejaVu Sans).
- `python pipeline/sync_game_assets.py --mode link`
- `godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/FilmotecaSmokeTest.gd`
- Añadir `FILMOTECA_CARTEL=filmoteca_carteles_archivo` para comprobar la variante de archivo.
- `CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/FilmotecaCapture.gd -- filmoteca`

[Portal del Ayuntamiento de Santander](https://www.santander.es/servicios-ciudadano/areas-tematicas/otros-espacios-culturales/filmoteca-cantabria), [memoria de la Filmoteca](https://filmotecacantabria.es/es/wp-content/uploads/2022/06/memoria-filmoteca-2021.pdf) y Street View de Bonifaz 6, agosto de 2026, panorama `dn3-_tdjaoVYYvSW0YffdA`. El encuadre cenital coincide con la ortofoto PNOA Máxima Actualidad, Instituto Geográfico Nacional, EPSG:25830 `435318,4812589,435398,4812669`.
