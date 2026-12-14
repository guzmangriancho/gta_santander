# Colegio Las Esclavas

Paseo de Pérez Galdós 41, Santander. Recreación exterior: fachada principal y capilla, los dos patios interiores sin cubrir, cuerpos traseros, polideportivo de cubierta verde con lucernarios, tres zonas de baloncesto y una de fútbol. El borde bajo del jardín delantero, la contención lateral y las verjas de las pistas se modelan por tramos documentados; no se dibuja un cierre continuo de parcela. No hay interiores. Alturas, carpintería secundaria y algunos remates se aproximan a partir de las fotos, no son mediciones.

- [Colegio, fachada](https://santander.esclavasscj.com/wp-content/uploads/sites/19/2026/02/Fachada.jpg) y [fotos de las instalaciones](https://santander.esclavasscj.com/alquiler-de-nuestras-instalaciones/), consultadas como referencia, no incorporadas a las texturas.
- [Educantabria, ficha del centro](https://www.educantabria.es/centros/buscador-de-centros/39008105-cc-sagrado-corazon-esclavas); Catastro INSPIRE GetParcel `7134610VP3173C`, EPSG:25830, combinado con las seis partes de `c_32_13` en el mapa.
- [IGN/SCNE, PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=436856%2C4813008%2C437056%2C4813230&WIDTH=1000&HEIGHT=1110&FORMAT=image%2Fpng), CC BY 4.0. Norte arriba, 200 × 222 m. El ramal de calzada ya dibujado dentro del recinto es del mapa original y se conserva en esta intervención.

Regenera con `python pipeline/landmarks/las_esclavas.py` desde la raíz. Recorte GTAB comprobado de 268 triángulos; no altera mallas nativas de calzada, acera ni terreno. Los acabados siguen el firme que carga el juego, incluidas las áreas peatonales GTAR que están por encima del terreno. Las fuentes de los materiales se crean por procedimiento.

`LasEsclavasSmokeTest.gd`: dos recorridos con el peatón, patio/pistas (5 hitos) y acera de la capilla (7), ida y vuelta, colisión de capilla y verja, tres rayos en calzada nativa, F1, F5 y streaming. `LasEsclavasCapture.gd`: cámaras de la comparativa PNOA/antes/después y vistas a escala de juego.
