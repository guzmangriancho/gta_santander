# Dársena de Molnedo: cantiles y espigón de Puertochico

Tramo de juego posterior a Calderón, Pereda y Los Raqueros. Rehace el borde portuario fijo, no el club ni el plano de fin de obra de la marina real.

Se trazó el remate superior del muro sobre ortofoto [IGN / PNOA](https://www.ign.es/wms-inspire/pnoa-ma) y se contrastó con [World Imagery, misma caja EPSG:25830](https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox=435495,4812338,436035,4812538&bboxSR=25830&imageSR=25830&size=1620,600&format=jpg&f=image). Transformación: X = este − 435192; Z = 4812440 − norte. La sombra del muro y el borde inferior visible en bajamar no se usaron para ensanchar el relleno. La [galería histórica de El Diario Montañés](https://www.eldiariomontanes.es/santander/paso-tiempo-darsena-molnedo-imagenes-20241023150343-ga.html) y las [vistas de la Autoridad Portuaria desde el agua, noviembre de 2026](https://www.puertosantander.es/es/noticias/se-inician-los-trabajos-de-sustitucion-de-los-pilotes-de-los-pantalanes-ubicados-al-sur-de) separan la pasarela, el frente pétreo bajo Castelar, la rampa y el rompeolas flotante. La foto de obras acredita el inicio de los pilotes, no cómo quedó terminada la reforma. No se recrea la maquinaria. Las cotas son un ajuste para enlazar con el terreno jugable, no un levantamiento altimétrico de obra.

- Plataforma fija de unos 14.240 m² con piedra, pavimento del paseo, espigón con coronación estrecha, rampa, baliza y cantiles orientados hacia el agua. Las luces del recinto y el edificio del club quedan fuera de este bloque. Las galerías se representan como relieves y arcos oscuros, no como túneles accesibles.
- Recortes GTCT en `c_30_11`, `c_30_12` y `c_31_11`: se retiran tierra y colisión emergente dentro del perímetro de esta actuación. El volumen del espigón es ahora un activo, no un caballón de terreno. GTAT, red viaria, marcas y GTAR principal sin cambios. El GTAR menor cambia solo en la franja interna del viejo espigón y la lengua baja que invadía el agua al NE. Se recortan GTAR de aceras y GTAP únicamente donde la nueva obra o el agua los sustituye. No hay cambios en `c_29_11` ni en el catálogo de superficies de la zona antigua `centro/puerto_chico`.
- Continuidad con Pereda en X=323,71, y con el mundo por las costuras X=808 y Z=−60. Probar junto con cualquier cambio posterior de pavimento global: no regenerar el GTCT desde GTAT sin las máscaras del puerto, ni volver a hornear aceras sobre el agua o sobre las cubiertas nuevas. Los pontones son una fase distinta y no se usan para delimitar el terreno fijo.

Generación determinista: `PYTHONPATH=. python pipeline/landmarks/darsena_molnedo.py` desde la raíz, seguido de `python pipeline/sync_game_assets.py`. La base por defecto es Los Raqueros `3925c3f`. Validación en Godot:

```sh
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/DarsenaMolnedoSmokeTest.gd
CAPTURE_DIR=/tmp/molnedo godot --path game --rendering-method gl_compatibility --script res://scripts/tests/DarsenaMolnedoCapture.gd -- revision normal
CAPTURE_DIR=/tmp/molnedo godot --path game --rendering-method gl_compatibility --script res://scripts/tests/DarsenaMolnedoCapture.gd -- revisionf1 normal aerea
```
