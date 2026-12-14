# Campo Municipal de Golf de Mataleñas

Nueve greens, calles y áreas de arena en el terreno del mapa. No incluye minijuego, hoyos jugables, reglas, flags ni cambios en el club, la costa, el parque, la batería o el recorrido público. Entrada al oeste desde la Avenida del Faro, finca [OSM 4924784](https://www.openstreetmap.org/way/4924784), en `c_31_16`, `c_31_17`, `c_32_16`, `c_32_17`. La zona de prácticas al otro lado de la avenida (OSM 909258358) no se repinta.

## Referencias y decisiones

- [Instituto Municipal de Deportes](https://www.santanderdeportes.com/static.php?c=19) y [Real Federación Española de Golf](https://rfegolf.es/club/club-de-golf-matalenas): nueve hoyos distintos; la vuelta usa el mismo campo. No se atribuyen números de hoyo a cada máscara.
- [PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), IGN / SCNE, CC BY 4.0: EPSG:25830 `435950,4814540,436900,4815490`, 1900², norte arriba. SHA-256: `021eaa4dc99046f203df5798dbfb5ead3eb1e2bc587da7f3fad4c4625b643cd9`. Se comparan posición y planta con [Google Maps, satélite](https://www.google.com/maps/@43.48584,-3.78521,17z/data=!3m1!1e3). No se usa ninguna foto como textura.
- [El campo en imágenes, El Diario Montañés, 12/06/2024](https://www.eldiariomontanes.es/santander/campo-imagenes-20240612071029-ga.html): fotos a pie mirando desde un green a la linde, desde la linde hacia el césped y desde una salida en pendiente. Referencia de la arena clara, borde de tierra delgado y césped más corto y uniforme. La obra desplazó dos greens. Se cotejaron las huellas visibles con la ortofoto, sin copiar ciegamente la planta de OSM. Los límites de siega cambian y son aproximados.
- Las nueve formas verdes y los 27 polígonos de arena (incluidos los visibles junto a la zona de entrenamiento de la finca principal) y dos calles se basan en OSM, [© colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL 1.0. El trazado reducido y sus IDs están en `pipeline/landmarks/golf_matalenas_layout.json`. Se completan las calles y una zona de aproximación a partir de la ortofoto. No se representan tees numerados ni las franjas exactas de siega de una fecha concreta.

## Terreno y material

Una máscara RGB georreferenciada asigna calle, green y arena al mismo terreno nativo cerca y en el horizonte. Hierba de Pereda y grano existente, sin capas físicas superpuestas. Las huellas se recortan con los triángulos reales de GTAR/GTAP y se restablece una franja sin pintura tras difuminar. En 16 búnkeres se rebajan 22 vértices del MDT entre unos 0,14 y 0,40 m, sin tocar vértices de unión ni celdas que interfieren con capa vial o peatonal. Los búnkeres pequeños sin muestras seguras quedan como acabado de arena; no se reproduce la sección fina de sus labios a resolución de 5 m. La costa, el follaje y los senderos quedan como estaban. El contraste y el tono de la arena son aproximaciones. No se midió rendimiento.

## Reproducir las pruebas

```sh
python -m pipeline.landmarks.golf_matalenas
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/GolfMatalenasSmokeTest.gd
CAPTURE_DIR=/tmp/golf godot --path game --rendering-method gl_compatibility --script res://scripts/tests/GolfMatalenasCapture.gd -- entrega normal
```

El test recorre dos búnkeres, la transición de chunks y el sendero público hacia Cabo Menor con el peatón en ambos sentidos sin salto. Comprueba rayos de suelo con cotas originales y finales, la descarga y recarga, F1 y F5. Para el control original, montar la `world_index` y recursos del padre con los cuatro chunks de terreno sin modificar y los mismos assets vecinos, y pasar su ruta por `SMOKE_WORLD` o `CAPTURE_WORLD`. En el capturador, `control` apaga solo la máscara de golf; `entrega-f1`, `terreno-f1` y `original-f1` activan F1 en los tres estados. El acabado es terreno, por lo que F1 no debe ocultarlo.

La ejecución original y la final dieron 16/16 comprobaciones. En cenital F1, el cambio de relieve por sí solo afectó 1.771 píxeles y añadir la máscara afectó 44.245 píxeles; no se observaron cambios fuera del campo. La comparativa normal se revisó a tamaño original y a 390 px.
