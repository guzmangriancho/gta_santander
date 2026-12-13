# Pavimento urbano por manzanas

El piloto sustituye la máscara de dos franjas del Banco de España por una máscara de manzanas completas. El pavimento es el valor por defecto dentro de los bloques densos que se pueden delimitar; se restan los parques, jardines y zonas verdes conocidos. No es una clasificación de todas las manzanas de Santander.

- Área de la máscara: X −900 a 630 m, Z −350 a 260 m, unos 0,75 m por píxel. El shader comparte la máscara entre terreno cercano y lejano. El material se mezcla entre Y 1,65 y 2,20 m para proteger el borde de agua. Conserva carreteras, aceras, plazas y senda modeladas: solo cambia el material del suelo base.
- Se cierran manzanas con el viario de superficie de `datos_reales/vectorial/calles_osm.geojson` (sin túneles, puentes, escaleras o senderos). Se aceptan polígonos entre 120 y 43.000 m², con al menos 160 m² y un 20 % de ocupación por edificios de `edificios_catastro.geojson`. También entran plazas peatonales explícitas. Manzanas abiertas o poco densas quedan sin clasificar.
- La máscara resta parques, jardines, recintos de juego y otros usos verdes de `peatonal_osm.geojson`, más tres parterres visibles alrededor del Banco de España comprobados sobre ortofoto PNOA. No inventa césped en los huecos de la huella edificada. Jardines de Pereda conserva su suelo verde y los caminos ya modelados.

## Reproducción y fuentes

Desde la raíz: `python3 pipeline/pilots/suelo_urbano_manzanas.py` (Shapely 2, Rasterio, NumPy y Pillow). El script verifica seis puntos de control y produce `game/pilot_coastal_materials/atlas-centro-manzanas.png`: 110 manzanas cerradas, 531.859 m² en la máscara de pavimento (incluye suelo cubierto por geometría propia) y 55.687 m² de zonas verdes protegidas en el área de la máscara.

Datos de viario, plazas y vegetación: © [colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL. Huellas de edificios: Dirección General del Catastro, datos del repositorio. Referencia visual del Banco: [Ortofoto PNOA / IGN](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434704,4812252,434818,4812352&WIDTH=912&HEIGHT=800); la ortofoto no está incluida.

`BancoEspanaCapture.gd` conserva las vistas del Banco y añade `district` para un cenital de conjunto. La opción `paving-control` desactiva el material, no repone el piloto antiguo.
