# Rampa de Sotileza y Cabildo de Arriba

La conexión de Calle Alta con Cádiz ya existe en el chunk `c_27_11`: `e_27_11_0004`, OSM 4336984, ancho de grafo 4,10 m y longitud 183,18 m. Las cotas de superficie medidas en los extremos son 19,992 m y 4,238 m. El perfil GTAR no coincide siempre con el spline del grafo. No se regeneran la calzada, las aceras, el terreno ni los edificios vecinos. La boca de Pasaje de Peña, los accesos auxiliares del parque y las casas conservan la geometría del mapa base.

## Intervención
- Paredón junto a la acera interior del tramo bajo: mampostería, remate de color óxido, barandilla, vegetación dispersa y placa. El texto original de Pereda se compuso de nuevo en cursiva. No se copiaron la caligrafía de la obra de Concha García ni fotografías; se simplificaron la altura, extensión y trazado para encajarlos en el terreno del juego.
- *Hacia el futuro*, de Baltazar Torres: figura en vestido rojo con catalejo, mástil azul de 8,02 m y olas doradas en relieve. El centro se ajusta ligeramente respecto al punto de Maps para colocarlo al borde del sendero nativo sin pisarlo. La peana se hunde en la pendiente y no sustituye el pavimento.

## Comprobaciones
- El generador `pipeline/landmarks/sotileza.py` comprueba las huellas visible y de colisión contra los triángulos GTAR (incluidas marcas y aceras) y GTAP. Mínimo calzada/marcas 1,856 m y aceras/senderos 0,123 m; ninguna intersección. Las mallas de calle quedan byte por byte iguales.
- `SotilezaSmokeTest.gd`: el peatón supera 49 de 49 puntos en ambos sentidos, termina apoyado y tarda el mismo número de frames con y sin los dos colisionadores nuevos. IDs del Paredón y el mástil, F1, F5 y streaming verificados. Seis pares F1 idénticos píxel a píxel a la versión sin la zona. No se afirma que cada conexión lateral del parque sea transitable.
- En la primera captura el rótulo salió invertido y el remate coincidía con la cara del muro; corregidos con UV orientadas desde la calle y un desplazamiento de 14 mm del remate. Procedimiento recogido en el manual.

## Referencias
- [MAS, ficha de Sotileza y Hacia el futuro](https://www.museosantandermas.es/es/exposiciones/fuera-del-mas/2010/concha-garcia-baltazar-torres-sotileza.html).
- [Ayuntamiento de Santander, restauración de las intervenciones artísticas](https://www.santander.es/content/ayuntamiento-restaura-intervenciones-artisticas-rampa-sotileza).
- [Pereda, Sotileza, edición de Project Gutenberg](https://www.gutenberg.org/ebooks/49388).
- [Ortofoto PNOA de referencia, IGN / SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434371,4812151,434495,4812275&WIDTH=800&HEIGHT=800).
