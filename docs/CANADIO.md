# Plaza de Cañadío

Zona `centro/canadio`, chunk `c_29_12`. Se mantiene la explanada original y sus conexiones a las calles. Añade 69 piezas: una escalinata de granito con seis peldaños y tres líneas de barandilla de forja, dos farolas ornamentales sobre pedestales circulares, seis árboles alineados en el lado oeste con farolas de dos globos, bancos, bolardos, jardineras y dos grupos de terrazas. El mobiliario que puede reutilizarse se guarda en la biblioteca común.

La plaza recibe losas grises con fajas oscuras en los 138 triángulos superiores de GTAP asociados a `plaza_45744817_4f4182`. Las juntas abiertas entre las celdas de 5 y 10 m se cierran en el GTAP original al dividir diez triángulos gruesos por doce puntos que ya están en las aristas vecinas. No se levantan losas ni cambian las coordenadas de los vértices; la malla cosida es también la colisión original. Los peldaños siguen las cotas del juego y la colisión de paso suaviza las contrahuellas, para que el jugador pueda subir y bajar sin saltar. Las terrazas y la forja se simplifican; no se recrea cada silla, cada comercio ni todos los motivos de las lámparas. La iglesia de Santa Lucía y las fachadas genéricas quedan sin modificar. Las calzadas y el terreno de los alrededores no se modifican.

## Referencias contrastadas

| Fuente | Aplicación y límites |
| --- | --- |
| [Google Maps, satélite](https://www.google.com/maps/@43.46357,-3.8011834,156m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) | Confirmar orientación, contorno, zona de sombra y distribución general. No se redistribuye ni se usa como textura. |
| [Ortofoto PNOA del IGN, recorte exacto](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=435095,4812542,435184,4812631&WIDTH=890&HEIGHT=890) | Fajas del pavimento, centros de pedestales, fila del arbolado y huella de pérgolas/sombrillas. Consultada 12 dic 2026; fecha de vuelo no verificada. Obra derivada de PNOA Máxima Actualidad, IGN / SCNE, [CC BY 4.0](https://www.scne.es/productos_info.html). |
| [OSM, plaza](https://www.openstreetmap.org/way/45744817), [acceso](https://www.openstreetmap.org/way/714695937) y [paso inferior](https://www.openstreetmap.org/way/714695938) | La traza del acceso no mide el ancho de la escalinata. |
| [El Tomavistas, septiembre de 2024](https://eltomavistasdesantander.com/2024/09/07/la-belleza-de-la-plaza-de-canadio-una-manana-de-septiembre/) y [Turismo de Santander](https://turismo.santander.es/que-hacer/paseos-por-santander/santander-monumental-y-comercial) | Distintos puntos de vista de la plaza y relación entre terrazas, barandilla y frente urbano. |
| [Descubre Santander](https://descubresantander.es/plazas-de-santander/plaza-de-canadio/) y [detalle de las farolas](https://www.eldiariomontanes.es/santander/farola-fanales-diferentes-20180111233419-ntvo.html) | Pedestales de piedra, brazos, globos, juntas y bandas del suelo. |
| [El Diario Montañés, galería histórica](https://www.eldiariomontanes.es/fotos/santander/201608/22/vistas-antiguas-plaza-canadio-202410691648-mm.html) y [fotos a pie, 2011](https://loqueseveyoye.blogspot.com/2011/01/plaza-de-canadio-de-santander-de-dia.html) | Escalinata ancha y barandillas de diagonales y anillos; árboles y lámparas dobles. El mobiliario móvil y la vegetación varían entre fechas. |

No se incorporan fotos de terceros al juego. La fotografía aérea de la comparativa y la cámara cenital del juego están al norte, con el mismo cuadrado de 89 m y centro de juego `(-52.5,-146.5)` en XZ. Los contornos parcelarios y de las cubiertas del mapa base no se remodelan.

## Repetir la comprobación

```sh
# Solo para regenerar GLB: instalar numpy, shapely y Pillow en el entorno de la pipeline.
python pipeline/landmarks/canadio.py
python pipeline/landmarks/canadio_deck.py # comprueba la junta; --write para coser la exportación original
python pipeline/sync_game_assets.py
godot --headless --path game --editor --import
godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/CanadioSmokeTest.gd
CAPTURE_DIR=/tmp/canadio-capturas godot --path game --script res://scripts/tests/CanadioCapture.gd -- despues noche
```

Las tomas de antes y después usan las mismas cámaras. La vista nocturna usa luces de prueba junto a las farolas; no añade un ciclo día/noche al juego. Se recorre la plaza con el controlador de peatón hasta la escalinata y se prueban subida y bajada. Desde la acera norte de Daoíz y Velarde, la ruta peatonal cartografiada hasta la plaza se recorre sin saltar. El atajo recto desde el lado de Hernán Cortés sigue cruzando la calzada y el bordillo previos de Daoíz y Velarde; requiere un salto. No se retocó la acera viaria fuera de la plaza. La prueba verifica también que se conservan el ID de F6/K, los vértices originales y la junta reparada, el acabado tras F5 y la carga de objetos al salir y volver.
