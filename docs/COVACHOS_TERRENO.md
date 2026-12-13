# Playa de Covachos e islote del Castro

El terreno de partida tenía la cala, pero dejaba a cota submarina el Castro y su tómbolo. El interior del islote se reconstruye con el MDT05 incluido en `datos_reales/comun/mdt05_continuo.tif`, conservando su silueta de roca y el núcleo verde. La ortofoto sirve para delimitar el islote, la arena y los afloramientos, no para medir alturas o profundidades. Se mantiene la cota del agua original (0 m): la lengua de arena se muestra como una bajamar aproximada que no cambia con el tiempo. No se reconstruye la batimetría. La malla panorámica de 50 m representa el volumen del Castro; la lengua estrecha se representa en la malla cercana de 5 m.

Se elimina la franja de falsa arena del promontorio oeste sin sustituir la pequeña playa real. Se añaden 31 grupos de lastras con colisión (5372 triángulos), caliza húmeda y crecimiento de algas en tramos rocosos, espuma de rompiente y un borde suave en la arena. La máscara RGBA conserva sus canales sin premultiplicar. No se modifican calles, caminos, edificios ni el nivel del mar. Se actualizan 2837 vértices de terreno en cuatro bloques, con alturas y normales comunes en los bordes.

## Reproducción y pruebas

Desde la raíz del repositorio, `python pipeline/pilots/costa_covachos.py`. El generador vuelve a leer las mallas originales de `cff8e1b57c0ddbf54613bf745d8c92c64701769f` en Git. Requiere NumPy, rasterio, SciPy, Pillow, contourpy y Shapely.

`CovachosSmokeTest.gd` verifica colisión en los 31 grupos y los ciclos de recarga y streaming; los 219 sondeos desde la playa hasta el islote son continuos sobre el agua (mínimo 0,42 m); los sondeos laterales siguen bajo el agua. El sondeo alto del Castro da 41,47 m; el máximo reconstruido de la malla es 42,50 m. Son pruebas de colisión de terreno, no de navegación general por la cala. `CaboMayorCoastSmokeTest.gd` y `MagdalenaFoamSmokeTest.gd` pasan. `MorteraPlazaSmokeTest.gd` falla en exactamente las mismas dos pruebas de cruce automático de bordillo que la base; no cambia este commit.

`CovachosCapture.gd` produce vistas desde el aire, desde el mar y desde la playa. La vista aérea de 700 m de lado usa el mismo encuadre que la [ortofoto PNOA (IGN / SCNE, CC BY 4.0)](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=426035,4813650,426735,4814350&WIDTH=900&HEIGHT=900). [Turismo de Cantabria](https://turismodecantabria.com/playas/playa-de-covachos/) describe el acceso al islote en bajamar.
