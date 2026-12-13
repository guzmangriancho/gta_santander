# Pavimento de manzanas en Liencres y Mortera

Las manzanas confirmadas reciben el material de plaza, con exclusiones para jardines, prados, terrenos agrícolas y superficies hechas a mano. Los bloques salen de los recintos del viario de OpenStreetMap, contrastados con la concentración de edificios del Catastro. Donde el viario no cierra una manzana pero la ortofoto permite seguir su borde, se añade el perímetro trazado en `pipeline/pilots/suelo_urbano_pielagos.py`. No es un levantamiento catastral del pavimento real: se aplica el acabado de juego que comparten las plazas.

| Núcleo | Bloques del viario | Recintos trazados en PNOA | Unión después de excluir verdes y obra previa |
| --- | ---: | ---: | ---: |
| Liencres | 15 | 22 | 315.781 m² |
| Mortera | 10 | 14 | 248.246 m² |

Los recintos pueden solaparse; la columna de superficie mide la unión, no la suma. Los 13 PNG añaden la máscara de la superficie a sectores con límites de revisión locales X/Z `(-11102,-630)` a `(-9642,660)` en Liencres y `(-10832,1240)` a `(-9392,2520)` en Mortera. Viviendas dispersas, bolsas periféricas sin contorno confirmado y el núcleo siguiente al sureste de Mortera no forman parte de este cambio. Algunas manzanas occidentales llegan hasta el límite de revisión. La plaza de Mortera, sus superficies hechas a mano y sus zonas verdes conocidas no se repintan. No se modifican los modelos, calles, alturas, aceras ni colisiones.

El test `PavimentoPielagosSmokeTest.gd` comprueba los PNG importados, 10 puntos representativos de pavimento o zonas excluidas, y que los dos niveles del terreno usan la misma máscara. La generación repite los mismos hashes y las 15 uniones de halos entre teselas nuevas son idénticas. El generador no escribe las teselas existentes de Santander. Para regenerar usar `python pipeline/pilots/suelo_urbano_pielagos.py`, con el extra `coast` de las dependencias del pipeline (Rasterio y Shapely); para ver el resultado con la cámara fija usar `PavimentoPielagosCapture.gd` con `liencres` o `mortera`. El modo `old` apaga el atlas urbano, y en estas dos vistas no hay teselas antiguas del atlas.

Fuentes: PNOA / IGN-SCNE, [© colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright), y Catastro / INSPIRE; extractos y atribución exactos en `datos_reales/manifest.json`.
