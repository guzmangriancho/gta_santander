# Duna de Zaera y explanada del dique de Gamazo

Recreación exterior del conjunto construido: pasarela de coronación, ladera triangular de césped, seis bandas de grada con escaleras intercaladas, rampa oeste, paseos de proa y del cantil, fachada oriental de vidrio acanalado, barandillas y postes de luz inclinados. En el dique se conserva el emplazamiento y se termina el vaso de sillería, las banquetas curvas, la coronación, el drenaje longitudinal y la protección peatonal. No se interviene en la Caseta de Bombas, el Palacio de Festivales, los edificios del CEAR, el paso existente por la boca del dique ni la rampa de servicio al varadero. Sin vehículos nuevos ni embarcaciones estáticas.

Se representa la obra con su acabado de madera original, no la reforma municipal anunciada. Los itinerarios son jugables; este modelo no supone que el lugar esté abierto al público en la realidad. Huellas, bordes, proporciones y mobiliario se contrastaron en ortofoto y fotografías. Las cotas menores, materiales y desniveles de unión se aproximan para casar con el escenario; no son un levantamiento de obra. No se recrean los interiores.

## Referencias

- [Ortofoto PNOA/IGN, ETRS89 / UTM 30](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=436021%2C4812320%2C436302%2C4812510&WIDTH=1686&HEIGHT=1140&FORMAT=image%2Fpng): planta de gradas, paseo, dique, césped y posición de postes. No se redistribuye la ortofoto.
- [SADISA: instalaciones del CEAR en la Duna Zaera](https://www.sadisa.es/proyectos/251-nuevas-instalaciones-del-centro-de-alto-rendimiento-real-federacion-espanola-de-vela-en-la-duna-zaera-santander): fotos terminadas, hormigón, vidrios en U y accesos.
- [José Díez: Duna y Dique de Gamazo](https://jdiezfoto.es/renovacion-de-la-zona-del-dique-de-gamazo-y-nueva-duna-de-zaera/) y [El Tomavistas de Santander: fotos de obra](https://eltomavistasdesantander.com/2013/10/03/la-duna-del-cear-de-vela-va-cogiendo-forma/): cubierta ajardinada, juntas de la grada, cantil y postes.
- [Autores de la rehabilitación del dique: ficha y fotos en Portus](https://portusonline.org/rehabilitacion-del-dique-y-explanada-del-muelle-en-gamazo-2/): trazado ovalado en cabecera, banquetas, sillería, canal y borde. Se conserva el paso existente en la boca, sin volver a modelar la compuerta.
- [Ayuntamiento de Santander: proyecto de recuperación](https://www.santander.es/content/ayuntamiento-aprueba-proyecto-recuperacion-duna-gamazo): sustitución del pavimento anunciada, no representada como obra construida.

## Generación y pruebas

```sh
python pipeline/landmarks/duna_zaera.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/DunaZaeraSmokeTest.gd
CAPTURE_DIR=/ruta/de/capturas godot --path game --audio-driver Dummy --rendering-method gl_compatibility --script res://scripts/tests/DunaZaeraCapture.gd -- despues aerea,calle,sur,acceso,dique
```

La zona `centro/duna_zaera` contiene un modelo y su colisión peatonal. Se recortan por dos polígonos las superficies nativas `GTCT` y `GTAP` y el grupo peatonal 2 de `GTAR`, únicamente en `c_31_11`. Se conservan los grupos 0/1/3, los grafos de calzada y carril, el terreno de base, la huella de edificios y todos los demás chunks. Se verifican cotas, cierres, streaming y cinco rutas de ida y vuelta, incluyendo una junto al dique.
