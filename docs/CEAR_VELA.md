# CEAR de Vela Príncipe Felipe, Puertochico

La ficha cubre la sede original de Gamazo y su acceso inmediato por la rampa de Prácticos. Recrea la bóveda de zinc, la nave longitudinal con dos lucernarios, el óculo, las pilastras y cristaleras del muelle, los mástiles fijos, la explanada y su muro de piedra. Sin interiores accesibles ni embarcaciones. La Duna de Zaera y su hangar de 2014, el dique y las Naves de Gamazo son ubicaciones aparte.

- Se conservan la Casa de Prácticos (`6127401VP3162E`), los objetos y el cantil de la dársena, el Palacio de Festivales, la Escuela de Náutica, la Duna y el itinerario público por Gamazo.
- El modelo sustituye las seis partes del edificio `6226001VP3162E` en `c_31_11`; solo se eliminan 428 triángulos de ese edificio. No se tocan vértices, materiales o triángulos ajenos de GTAB. El generador ajusta solo los triángulos de servicio GTAR dentro de la huella y su margen de 14 cm. Germán Gamazo, aceras, bici y señalización no se modifican. Se mantienen las mallas GTAP, el terreno y los grafos de calzada.
- Modelo visual y colisión separados en `assets/biblioteca/local/centro/cear_vela`. Origen `(828, -34)` y giro `-9.974°`; alturas en el sistema del juego. La geometría de pavimento tiene pendientes adaptadas a la rasante del motor, no es un levantamiento de cotas. El archivo de catálogo, la zona y el modelo no añaden spawns.

## Fuentes

- [PNOA/IGN, recorte utilizado](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=435990%2C4812310%2C436265%2C4812520&WIDTH=1375&HEIGHT=1050&FORMAT=image%2Fpng), huella y porción de muelle, EPSG:25830. Las sombras no se usaron como líneas de cubierta.
- [Junquera Arquitectos](https://junqueraarquitectos.com/projects-archive/centro-de-alto-rendimiento-deportivo-de-vela-santander/), fases de la sede y referencias de ambas naves, sus vidrios, cubierta, encuentro con el muelle y mástiles fijos.
- [RFEV, reforma de 2025](https://rfev.es/el-cear-de-vela-de-santander-inicia-su-proceso-de-modernizacion-con-una-inversion-de-900-000-euros-del-csd/) y [Gobierno de Cantabria, octubre de 2026](https://www.cantabria.es/web/comunicados/w/mart%C3%ADnez-abad-visita-las-obras-de-acondicionamiento-de-la-residencia-del-cear-de-vela-de-santander), renovación de la cubierta y de las cristaleras del oeste.
- [Consejo Superior de Deportes](https://www.csd.gob.es/es/csd/instalaciones/centros-de-alto-rendimiento-y-tecnificacion-deportiva/centros-de-alto-rendimiento/cear-en-detalle/centro-3) y [El Diario Montañés, dársena y rampa de Prácticos](https://www.eldiariomontanes.es/santander/grieta-puertochico-abre-20220624220101-ntvo.html), uso, rampa y muro.
- [SADISA, Duna de Zaera](https://www.sadisa.es/proyectos/251-nuevas-instalaciones-del-centro-de-alto-rendimiento-real-federacion-espanola-de-vela-en-la-duna-zaera-santander), ámbito separado.

## Reproducir y verificar

```sh
python pipeline/landmarks/cear_vela.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CearVelaSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CearVelaCapture.gd -- despues
```

Para capturar el antes sobre `d632c99`, usar `CAPTURE_WORLD` con las dos mallas anteriores y `CAPTURE_MAPA` con la zona `centro/cear_vela` explícitamente inactiva. La captura valida que esa zona no se cargue por descubrimiento automático.
