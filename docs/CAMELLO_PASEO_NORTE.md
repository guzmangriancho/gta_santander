# El Camello: borde norte del paseo

Se completa un tramo de 192,4 m en el lado de mar del paseo del aparcamiento. El eje del recorrido es el de OSM `724749833`; el borde sigue el giro de la plataforma visible en la ortofoto. El remate se une a un solo poste del tramo existente `724749838`, sin duplicar una segunda línea de barandilla. Se reutilizan los postes, vanos azules y pretil del conjunto de biblioteca de El Camello. El arreglo no cambia el vial, el aparcamiento, el paseo original, el nivel del mar ni los vehículos. No sustituye ningún edificio catastral.

- [PNOA / IGN y SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma): agosto de 2023, resolución nominal 0,15 m. Recorte base EPSG:25830, `436812,4812990,437592,4813690`, norte arriba. La línea de agua de la imagen no se usa para fijar cotas.
- [OpenStreetMap: tramo norte](https://www.openstreetmap.org/way/724749833) y [tramo sur](https://www.openstreetmap.org/way/724749838), © colaboradores de OpenStreetMap, ODbL. Se comprobó el borde con las caras peatonales y de carretera ya presentes en el juego, no solo con el eje.
- [Foto del paseo y del encuentro con la playa](http://playacostacan.blogspot.com/2013/05/paseo-del-aparcamiento-del-camello.html) (2013) y [vista actual publicada del aparcamiento y la barandilla](https://www.santanderquehacer.com/playa-del-camello/) (imagen alojada en 2025): poste de piedra, metal azul, losetas y remate enrasado. El catálogo de El Camello enlaza además las imágenes de detalle de abril de 2023. Geometría propia y materiales canónicos; no se incluye ninguna de esas fotos como textura.
- [Proyecto de semipeatonalización](https://www.eldiario.es/cantabria/ayuntamiento-santander-encarga-proyecto-reurbanizar-paseo-playa-camello_1_12401626.html): se documenta el encargo, no se da por ejecutado ni se introduce en el juego.

## Reproducir

```sh
python -B pipeline/landmarks/camello_paseo_norte.py
godot --headless --path game --script res://scripts/tests/CamelloPaseoNorteSmokeTest.gd
godot --headless --path game --script res://scripts/tests/CamelloSurfaceSmokeTest.gd
```

Se mantiene la geometría de GTAR/GTAP, recortando solo el hueco de hombro. El muro y el paño de unión se hacen en una malla, más una malla de colisión. El acabado, la profundidad de la cimentación y las cotas de apoyo son una aproximación adaptada al terreno del juego. No se recrean la plataforma rocosa intermareal, la inscripción ni las bajadas en este paso. La versión siguiente del sector debe contrastar esos puntos con fotos, PNOA y el relieve existente, sin colocar una nueva costa encima de la actual.
