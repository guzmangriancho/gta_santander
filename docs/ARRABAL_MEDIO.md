# El Arrabal y la Calle del Medio

Trama de Catastro y seis ejes de OSM conservados (chunk `c_28_12`), con 89 frentes seleccionados por orientación y visibilidad. Módulos de escaparates, rótulos ficticios, toldos, balcones de hierro y miradores sobre el volumen original. Solo exteriores: no se reproducen los negocios uno a uno ni se crean interiores. Las cubiertas y medianeras mantienen la geometría general. Un pavimento de piezas pequeñas cubre las dos calles peatonales y los márgenes del tramo alto del Arrabal, que conserva su calzada.

- [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434840,4812500,435000,4812640&WIDTH=1152&HEIGHT=1008), CC BY 4.0. Encuadre de 160 × 140 m, norte arriba. Fecha de vuelo sin comprobar.
- [Contexto histórico de ambos ejes](https://descubresantander.es/itinerario-del-centro-de-santander-ciudad/el-arrabal-calle-del-medio/) y [ruta del centro](https://turismo.santander.es/que-hacer/rutas-por-santander/centro-de-la-ciudad).
- Referencia visual: Google Maps satélite y Street View (3 del Medio y 9 Arrabal, agosto de 2025; 24 Arrabal y 7 Bailén, agosto de 2026). La imagen de entrega no redistribuye capturas de Google.

Generación: `python pipeline/landmarks/arrabal_medio.py` (NumPy, Pillow y Shapely 2.1), luego `python pipeline/sync_game_assets.py --mode link`. `ArrabalSmokeTest.gd`: seis recorridos con el controlador peatonal y tres comprobaciones de carga y descarga. `ArrabalCapture.gd`: vistas a ras de calle y planta ortográfica con el encuadre de PNOA.

La revisión retira el frente decorativo y el pavimento anterior sin cambiar los datos base.

Hay dos excepciones de movimiento en Calle del Medio: los saltos de cota nativos miden 14,9 y 15,0 cm. La revisión de capas no alcanza a los bordillos normales. Se conservan las seis pruebas de recorrido y se aplaza el controlador.
