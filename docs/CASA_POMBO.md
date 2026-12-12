# Casa Pombo, Santander

Pieza independiente de la plaza, en `centro/casa_pombo`. El edificio ocupa la parcela catastral `5127301VP3152E`, con cuatro cupulines de zinc, cubierta perimetral y patio de luces. La fachada de nueve ejes incorpora miradores de esquina, balcones de forja, balcón corrido, remate central y locales con arcos rebajados. El lateral desde Infantas conserva el ritmo de la calle; el otro lateral y las partes interiores de la cubierta están simplificados. No hay interiores accesibles.

Se suprimen únicamente 1.811 triángulos del volumen base de esta parcela en `c_29_11`; se conserva el recorte previo de Pombo. También se impide que el sistema de fachadas automáticas superponga ventanas y puertas del edificio genérico. El nuevo edificio tiene colisión exterior propia y no sustituye el suelo ni el mobiliario de la plaza.

Referencias: [galería actual del hotel](https://www.sohohoteles.com/en/hotel-soho-boutique-palacio-de-pombo-4-gallery/), [historia del Real Club de Regatas](https://realclubderegatas.com/historia/), [Google Maps satélite](https://www.google.com/maps/@43.46245,-3.80326,115m/data=!3m1!1e3) y Street View de la fachada (agosto de 2025, `boy9xG43h5paoM7_Cmf_ZA`) y de Infantas (julio de 2026, `u6B2ANWU8g3afw3uD0SnBw`), usados como referencia visual. [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434974,4812439,435064,4812529&WIDTH=900&HEIGHT=900), CC BY 4.0, recorte norte-arriba de 90 × 90 m para la comparación cenital.

```sh
python pipeline/landmarks/casa_pombo.py # --trim-native solo sobre la parcela sin recortar, en el commit de Plaza Pombo
python pipeline/sync_game_assets.py --mode link
godot --headless --editor --path game --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasaPomboSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CasaPomboCapture.gd -- casa-pombo
```

La prueba verifica una única copia del palacio, los 75 objetos previos de Pombo, la colisión exterior y recorridos a pie de 33 m por Infantas y 23 m por la acera sur. También descarga y recarga el edificio sin duplicarlo.
