# Paseo de Pereda: mobiliario, mediana y césped

La revisión del entorno de Los Raqueros se extiende al paseo marítimo entre Jardines de Pereda y Puertochico. Se mantienen las tres copas y los cuatro bancos del grupo de los bronces, la explanada despejada al este y el mobiliario útil que ya estaba en los Jardines de Pereda. Entre los jardines, el Palacete y los Raqueros se sustituyen las hileras genéricas de palmeras y bancos por árboles de copa compacta y 22 bancos ajustados al paseo. Las copas, sus centros y sus tamaños son aproximados; no se identifican las especies a partir de la foto. Se usan variantes ya presentes en la biblioteca.

## Mediana y césped

Se visten los 12 parterres de la mediana entre la glorieta del Palacete y Puertochico, la glorieta y la isleta triangular del extremo oriental. Los pasos transversales y los huecos de aparcamiento conservan su suelo. Las plantas de la mediana son decorativas; los troncos nuevos del paseo conservan la colisión de la biblioteca. El carril bici y las marcas no se tocan. Cuando el carril del juego difiere de la ortofoto, las anclas se separan del carril del juego.

El césped reutiliza la misma textura y periodo de 3,8 m del terreno ([césped base](CESPED_TERRENO.md)). Selección por áreas `garden` de OSM y color cocido de GTAP en `c_29_11`. Incluye la glorieta oeste y el triángulo junto a la rampa, y no vuelve a pintar los jardines ya modelados. La isleta oriental ocupa un tablero GTAR independiente en `c_30_12`; se reasigna solo ese tablero existente. Las dos reasignaciones preservan posiciones, normales, índices, colisiones y bordillos; no añaden una segunda superficie sobre las carreteras.

## Referencias

- [Ortofoto PNOA máxima actualidad](https://www.ign.es/wms-inspire/pnoa-ma), recorte EPSG:25830 `434785,4812258,435585,4812578`. Obra derivada de PNOA CC BY 4.0 scne.es. Norte arriba, `X = Este - 435192`, `Z = 4812440 - Norte`.
- [Paseo desde Puertochico y Jardines de Pereda](https://www.talesofawanderer.com/blog/2025/08/20/santander-puertochico-jardines-pereda-plaza-porticada/) y [Palacete desde tierra y la bahía](https://tufotodesantanderengrande.es/cantabria/fotos-palacete-embarcadero-santander/). Las fotos sirven para situar el mobiliario, no son texturas del juego.

## Comprobación

```sh
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PeredaCompletoSmokeTest.gd
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LosRaquerosSmokeTest.gd
CAPTURE_DIR=/tmp/pereda godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PeredaCompletoCapture.gd
```

La prueba del paseo comprueba el apoyo de las 150 anclas nuevas, las caras de las mallas antes y después de la reasignación, un recorrido real a pie en ambos sentidos, F1, F5, y la descarga y recarga de la isleta. Se verificó aparte que las huellas de los bancos y troncos nuevos no pisan la superficie roja del carril. La prueba de Los Raqueros conserva sus tres recorridos dobles y los estados históricos de los bronces. Las capturas fijan la planta y enseñan el estado de la mediana, la unión con los Jardines de Pereda y la isleta de Puertochico. Para repetir un antes y después, `PEREDA_PREVIEW_BASE_MAPA` puede apuntar al árbol `assets/mapa` sin esta revisión; mantiene cámara, luces y terreno base.
