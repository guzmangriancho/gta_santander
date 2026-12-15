# El Camello: paseo, mirador y bajada a la playa

La revisión reemplaza la entrega inicial del paseo norte (`c727014`). Completa el empalme con el paseo sur frente al Niño Neptuno, conserva la cenefa original de ondas y añade el mirador curvo y su escalera en el lado sur. Se reutilizan los postes de piedra, vanos azules y pretil de El Camello. No se cambian el nivel del mar, el tramo de calzada, los edificios, la escultura ni los vehículos.

- [PNOA / IGN y SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma): agosto de 2023, resolución nominal 0,15 m. El recorte de detalle y la cámara cenital comparten EPSG:25830, `437121.5,4813283.5,437238.5,4813388.5`, norte arriba, 780 × 700 píxeles. La forma del saliente y la posición de la bajada se leen en la ortofoto; la línea de agua no se usa para fijar cotas.
- [OpenStreetMap: tramo norte](https://www.openstreetmap.org/way/724749833) y [tramo sur](https://www.openstreetmap.org/way/724749838), © colaboradores de OpenStreetMap, ODbL. Ejes de partida contrastados con las caras reales GTAR/GTAP, no solo con los ejes.
- [Fotos del paseo y del encuentro con la playa](http://playacostacan.blogspot.com/2013/05/paseo-del-aparcamiento-del-camello.html) y [vista de la playa](https://www.santanderquehacer.com/playa-del-camello/): remate del muro, postes y metal azul. Se usa geometría propia y la textura canónica de El Camello, no fotos como texturas.
- [Cantabria, WCS de altitudes](https://geoservicios.cantabria.es/inspire/services/MDT/MapServer/WCSServer), `Altitudes_MDS_2018-19_sin_vegetación`, 1 m. La corrección local modifica 25 nodos y sus normales junto al muro y la bajada. Se excluye el valor constante de mar; las cotas finales se adaptan al terreno simplificado del juego. El número de peldaños no es una medición histórica. El borde intermareal y las rocas quedan para otra pieza.

## Generación y comprobaciones

```sh
python -B pipeline/landmarks/camello_mirador.py
python -B pipeline/sync_game_assets.py --mode link
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CamelloMiradorSmokeTest.gd
godot --headless --path game --script res://scripts/tests/CamelloPaseoNorteSmokeTest.gd
godot --headless --path game --script res://scripts/tests/CamelloSurfaceSmokeTest.gd
```

El generador toma el terreno nativo de `c727014` y las reglas anteriores al paseo norte de `3850409` para no acumular cambios entre regeneraciones. No sustituye los triángulos ni la colisión de GTAP/GTAR. La acera nativa y los rellenos proyectan el mismo motivo, a la misma escala y fase. El relleno del mirador se recorta contra GTAP, GTAR y el relleno norte; los dos paños nuevos comparten 4,985 m de borde sin solape. En la barandilla de arriba queda una sola línea, con un poste en el empalme y paso libre hacia la escalera.

En Godot: diferencias máximas de altura de 5 mm (norte) y 3 mm (sur) entre rayos sucesivos cada 10 cm en las rutas probadas; 351 rayos en la bajada, en tres líneas, sin tramos sin colisión. El peatón cruzó las dos uniones y la escalera en ambos sentidos, hasta la arena y de vuelta. Dos recargas F5 y una descarga y reentrada no duplicaron el mirador, el muro ni los postes. La auditoría de los cuatro GLB no encontró triángulos degenerados, duplicados ni normales opuestas al orden de sus vértices.
