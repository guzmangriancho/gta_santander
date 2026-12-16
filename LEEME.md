# Santander a escala real: dos bloques ancla

Datos descargados, recortados y comprobados el 10 de diciembre de 2026. Abre `cobertura.png` para ver ambos recortes sobre la ortofoto. Para empezar no hace falta ejecutar Python.

## Qué hay en el ZIP

| Capa | A · Centro / Cañadío / Puertochico | B · El Sardinero |
|---|---:|---:|
| Huellas de edificios (Catastro) | 1.206 | 374 |
| Partes de edificios, todas con dato de plantas (Catastro) | 7.753 | 3.280 |
| Calzada, ejes viarios (OSM) | 648 | 425 |
| Peatonal, parques y espacios públicos (OSM) | 1.331 | 795 |
| Comercios, hostelería, ocio, deporte y otros POI (OSM) | 771 | 220 |
| Tramos de costa y polígonos de playa (OSM) | 1 | 5 |
| Ortofoto de referencia PNOA | 2.680 × 2.000 px | 2.200 × 2.760 px |

**Relieve:** `datos_reales/comun/mdt05_santander_alternativo.tif` es terreno IGN descargado a **5 m nativos**, listo para usar en ambos bloques. **No incluye el MDT02 de 2 m**: he verificado el fichero oficial, pero no pude recuperar los bytes de la descarga para recortarlo. No se ha remuestreado ni renombrado el MDT05 para aparentar 2 m.

`datos_reales/seleccion_poi_bloques.csv` recoge un subconjunto (29 sitios) del inventario anterior y otras referencias comprobadas. `datos_reales/poi_fuera_de_bloque.csv` guarda 27 sitios para fases futuras, con su propia fuente y sin alterar los límites. Estadio y La Ballena quedan fuera; figuran como dos referencias geográficas de un solo hito a agrupar en el mapa general. Cuando el inventario previo no encajaba con un registro actual que se pudiera identificar, no se ha copiado su posición. Por ejemplo, no se ha usado la joyería OSM llamada Pandora para ubicar una discoteca. Que un negocio aparezca en OSM no confirma que siga abierto.

## Límites

Las cajas UTM son los recortes exactos, con límites de salida en metros. Las cajas WGS84 son sus envolventes geográficas; no son los cuatro vértices del polígono transformado. Las cifras completas están en `datos_reales/manifest.json`.

| Bloque | EPSG:25830: x mín., y mín., x máx., y máx. | WGS84: lat sur, lon oeste, lat norte, lon este | Tamaño |
|---|---|---|---|
| A | `434760, 4812200, 436100, 4813200` | `43.459865855, -3.806567271, 43.468984967, -3.789885068` | 1.340 × 1.000 m |
| B | `435940, 4813200, 437040, 4814580` | `43.468971284, -3.792142509, 43.481489502, -3.778382055` | 1.100 × 1.380 m |

Se contrastaron en la ortofoto y contra las geometrías OSM: A contiene los tramos cartografiados del Paseo de Pereda, la plaza de Cañadío, el puerto deportivo de Puertochico, y la subida del Río de la Pila hacia el tramo local de General Dávila (Paseo de Altamira en OSM). B contiene las geometrías completas de las dos playas, Piquío y el Gran Casino, así como los tramos de referencia de Plaza de Italia. Para los IDs y geometrías de control, consulta el manifiesto. No se ha deformado ni trasladado ninguna geometría.

## Importación

1. Descomprime y arrastra los TIFF y los GeoJSON de `datos_reales/bloque_a/` y `datos_reales/bloque_b/` a QGIS. Fija proyecto y capas a **EPSG:25830**. Los GeoJSON guardan `[este, norte]` en metros y declaran el CRS en `crs`, **una convención anterior a RFC 7946** pedida para este proyecto. Si tu lector fuerza WGS84, no los cargues con ese lector: usa QGIS y exporta a GeoPackage manteniendo EPSG:25830.
2. Para importar al motor usa un origen local común, por ejemplo `X0=434760, Y0=4812200`. Resta el origen para que 1 unidad sea 1 m y para evitar errores de precisión con coordenadas grandes. Usa este y norte como ejes del suelo y la cota como vertical. Adapta sus signos al motor. No escales el interior de los anclajes. Si recolocas los bloques al montar la isla, aplica el mismo desplazamiento a todas las capas del bloque.
3. En Catastro, `edificios_catastro` contiene una huella por edificio. El campo de plantas del edificio entero viene vacío en este extracto. `partes_edificios_catastro` guarda el número original de plantas sobre rasante para cada parte; usa `edificio_id` para enlazarla. El máximo por huella solo considera partes dentro del bloque y no es una altura en metros. Las alturas métricas verificadas quedan a `null`. Si necesitas extruir con una altura por planta, conserva una marca de **estimación** y no uses automáticamente 0 como altura.
4. OSM no codifica todas las aceras como geometría. `peatonal_osm` recoge líneas, puntos y polígonos mapeados; si un eje de calle declara `sidewalk=*`, la etiqueta se conserva, no se inventa un ancho ni una acera nueva. Campos ausentes como `width`, `lanes` o `maxspeed` quedan a `null`. Los POI que vienen de superficies o líneas se entregan como puntos representativos en el recorte, no necesariamente como entradas. `osm_id` y `osm_url` permiten revisar la fuente. Se deduplicaron por ID y, cuando coincidían nombre, categoría y geometría, entre nodo y objeto. La costa OSM y las playas no son batimetría.
5. Las ortofotos son GeoTIFF RGB a 0,50 m/píxel de salida, generados con `OI.OrthoimageCoverage` en el WMS oficial PNOA Máxima Actualidad. En seis puntos comprobados (tres por bloque), el mosaico informa de agosto de 2023 y 0,15 m nativos. Son imágenes de referencia y texturizado base, no los archivos COG nativos a su resolución original. Conviene separar y retocar la textura de pavimento, cubiertas, agua y sombras para el juego.

## MDT02 oficial, sin programar

- [Ficha exacta CNIG](https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=11340445): **`MDT02-ETRS89-HU30-0035-1-COB2.TIF`**, hoja MTN25 **0035-1 Santander**, 2018, 2 m, ETRS89 UTM 30N, COG, 67,45 MB en catálogo. Está verificada en el resultado oficial de «Buscar en mapa → Santander, Cantabria (Municipio)» con el producto «MDT02 - 2ª cobertura» marcado. Selecciona exactamente la variante `ETRS89-HU30`, no la WGS84 ni la hoja `0034-2` que también sale al buscar todo el municipio.
- Si la descarga se abre, guarda la hoja en `datos_reales/raw/`. Ambas cajas están dentro de la misma hoja. En QGIS: **Procesos → Caja de herramientas → GDAL → Recortar ráster por extensión**. Entrada: la hoja original. Extensión: oeste `434760`, este `437040`, sur `4812200`, norte `4814580`, en EPSG:25830. Guarda como `datos_reales/comun/mdt02_santander.tif`. La variante ETRS89 del catálogo evita tener que reproyectar. En Propiedades → Información comprueba EPSG:25830, tamaño de píxel 2 × 2 m y dimensiones objetivo 1.140 × 1.190 píxeles. Este es el proceso de recuperación manual; el recorte no se ha podido ejecutar sobre la hoja original.
- El MDT da cotas ortométricas del terreno, no alturas de edificios, y el IGN advierte que el dato sobre agua no es fiable. Usa una malla de agua separada para un nivel de mar coherente.

## Licencias y fuentes

- OpenStreetMap: **© colaboradores de OpenStreetMap**, [ODbL 1.0](https://www.openstreetmap.org/copyright). Se descargaron teselas XML de su [API oficial](https://api.openstreetmap.org/api/0.6/map); recorte original en UTM y filtrado por etiquetas. Se omitió una relación OSM sin nombre con miembros ausentes en la descarga. Mantén la atribución visible y revisa las obligaciones de compartir la base de datos derivada si la publicas; conserva las capas OSM y Catastro por separado.
- Catastro: **Dirección General del Catastro, Ministerio de Hacienda (ES.SDGC)**. [Ficha INSPIRE](https://www.catastro.hacienda.gob.es/webinspire/) · [ATOM edificios Cantabria](https://www.catastro.hacienda.gob.es/INSPIRE/buildings/39/ES.SDGC.bu.atom_39.xml) · [ZIP BU Santander 39900](https://www.catastro.hacienda.gob.es/INSPIRE/Buildings/39/39900-SANTANDER/A.ES.SDGC.BU.39900.zip), publicación de 21/08/2026. El servicio admite uso gratuito con la mención de autoría y propiedad de la Dirección General del Catastro.
- IGN / Sistema Cartográfico Nacional: **Obra derivada de PNOA Máxima Actualidad**, **IGN / SCNE, CC BY 4.0**. [WMS PNOA](https://www.ign.es/wms-inspire/pnoa-ma?service=WMS&request=GetCapabilities) · [política de datos IGN](https://www.ign.es/web/politica-datos). El fichero MDT05 incluido proviene de la cobertura oficial `Elevacion25830_5` y conserva la malla de 5 m. El enlace exacto de la petición consta en `manifest.json`.
- Cuadrícula oficial [MTN25 del IGN](https://certiserviciosgis.ign.es/servicios/rest/services/signa/Otros_elementos_cartograficos/MapServer/4) y [plano municipal de Santander](https://turismo.santander.es/sites/default/files/2026-01/PLANO%20DE%20SANTANDER_ES_DIGITAL.cleaned.pdf) como comprobaciones de cobertura y nombres. Las fuentes complementarias de POI están en los CSV.

## Qué se validó

Se abrieron todos los archivos incluidos y se comprobaron EPSG:25830, extensión, tamaño de píxel o geometrías válidas no vacías dentro del bloque, IDs únicos, y coherencia de coordenadas de los POI. Se generó `datos_reales/manifest.json` con recortes, recuentos, resultados y SHA-256. La validación completa queda pendiente solo del MDT02 de 2 m.

## Crear nuevas ubicaciones

Consulta las [reglas de construcción y revisión](docs/CREAR_UBICACIONES.md) antes de añadir o editar un hito.

## Santander Stories

[Manual de producción, episodios y plantilla de cámara](docs/santander-stories/README.md).
