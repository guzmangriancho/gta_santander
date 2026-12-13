# Densidad de masas forestales

La pasada original de vegetación se mantiene. Para recuperar masas que el MDSn de 2012 deja incompletas, la segunda pasada usa polígonos `natural=wood` o `landuse=forest` de OpenStreetMap, la textura oscura y rugosa de copa en ortofoto PNOA y al menos 25 muestras cercanas de altura de vegetación en el bloque ampliado. No usa el contorno del parque ni rellena toda la geometría forestal. Los ejemplares inferidos representan cobertura, no árboles inventariados ni una especie garantizada. Las zonas donde no coinciden las fuentes permanecen como estaban.

Se preservan caminos, costa, edificios, plazas, vegetación ya colocada y dunas abiertas. En La Magdalena se retira el rectángulo de exclusión general, sin retirar las protecciones locales. En Liencres, los contornos OSM de las dunas y playas se usan exclusivamente para no plantar; el material, geometría y agua del lugar quedan intactos.

## Resultados

* 30.312 copas de modelo en 333 celdas del mapa, frente a 20.321 en 329 celdas. De ellas, 9.359 son proxies de masa inferidos, que se distinguen internamente por el signo de densidad. En el pinar de Liencres hay 5.360, frente a 343 anteriores, con cero copas en los cuatro contornos de playa/duna excluidos.
* Cada proxy usa 49 triángulos y no proyecta sombra dinámica; máximo 1.100 instancias de ambos tipos por bloque y hasta ocho lotes de dibujo. Se conservan los modelos anteriores para las copas medidas. La prueba de motor comprueba carga, límite de lotes, alturas de LOD y retorno al bloque tras salir del sector.
* Dos generaciones coinciden byte a byte. Las alturas al suelo de todas las instancias se verificaron con las caras de terreno de 5 y 10 m.

## Reproducir

Extraer los 97 polígonos del mismo archivo regional verificado en `datos_reales/manifest.json` con `python pipeline/pilots/bosques_osm_extraer.py cantabria.osm.pbf datos_reales/vectorial/bosques_osm_juego.geojson`. Luego ejecutar `python pipeline/pilots/vegetacion_mapa.py SALIDA RASTER0 RASTER1 RASTER2 --forest datos_reales/vectorial/bosques_osm_juego.geojson` con las tres ventanas históricas MDSn indicadas en `data/processed/world/canopy_manifest.json`.

Fuentes: © colaboradores de OpenStreetMap, [ODbL 1.0](https://www.openstreetmap.org/copyright), [pinar de Liencres](https://www.openstreetmap.org/way/94776936), extracto [Geofabrik Cantabria](https://download.geofabrik.de/europe/spain/cantabria.html). Obra derivada de PNOA-LiDAR de primera cobertura y de ortofoto [PNOA](https://www.ign.es/wms-inspire/pnoa-ma), IGN/SCNE. El histórico MDSn no confirma troncos ni edades actuales.
