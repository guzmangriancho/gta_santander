# Naves de Gamazo, Fundación ENAIRE

Exterior de las dos antiguas naves rehabilitadas, con su plaza de acceso junto a Severiano Ballesteros. Se distinguen las cubiertas y sus alturas, el lucernario corrido, los dos testeros con molduras y remates, la marquesina oeste, la puerta y los rótulos. El entorno inmediato incluye el muro de contención ya existente, el banco continuo, dos parterres y una silueta simplificada de la escultura. El cartel es una interpretación gráfica, no anuncia una exposición. No se modelan interiores ni se añaden vehículos.

## Huella y límites

- Catastro `6427012VP3162E`, chunk `c_31_11`. Las proporciones y alturas de fachadas y cubiertas se estiman a partir de la planta y sección del proyecto, no de la extrusión catastral. El acceso conserva su posición real, al oeste bajo la marquesina.
- Se conserva el terreno cuadriculado original y su fichero de alturas. En el mesh de contorno, el plano del suelo de la plaza reemplaza solo las caras dentro del polígono derivado de la ortofoto. El mismo límite corta el embaldosado genérico y el grupo de aceras, sin tocar calzadas, marcas, carril bici ni red de tránsito. Los vértices originales se conservan; solo se añaden los del bisel recortado.
- El Palacio de Festivales, CEAR, Caseta de Bombas, Duna de Zaera y dique no se modifican. No se convierte el paseo en recinto cerrado.

## Fuentes

- [Fundación ENAIRE: sede de Santander](https://fundacionenaire.es/sede/las-naves-de-gamazo/)
- [Proyecto de rehabilitación, GFA2: planta, sección, alzados y fotografías](https://www.metalocus.es/es/noticias/rehabilitacion-de-los-antiguos-almacenes-gamazo-fundacion-enaire-por-gfa2-fernandez-abascal-y-muruzabal)
- [Premios Arquitectura: banco, marquesina, pavimento y ámbito de la obra](https://www.premiosarquitectura.org/proyectos/rehabilitacion-de-las-naves-de-gamazo-en-el-puerto-de-santander/)
- [Ministerio de Transportes: historia y alcance](https://www.transportes.gob.es/el-ministerio/blog-transportes/naves-de-gamazo-en-santander-cantabria)
- [IGN/PNOA: ortofoto de la parcela (EPSG:25830)](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=436217%2C4812428%2C436316%2C4812533&WIDTH=990&HEIGHT=1050&FORMAT=image%2Fpng)

## Comprobación

```sh
python pipeline/landmarks/naves_gamazo.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/NavesGamazoSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/NavesGamazoCapture.gd -- despues
```

La prueba recorre en ambos sentidos el acceso desde el oeste, el frente y el banco, el paso entre los parterres y el testero este. Comprueba las cubiertas, las puertas cerradas, el murete, las cotas de paso y la recarga del chunk. `CAPTURE_WORLD` y `CAPTURE_MAPA` permiten repetir la captura `antes` con los datos del commit base y sin la zona nueva.
