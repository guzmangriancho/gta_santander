# Escuela de Náutica y Planetario, Gamazo 1

Exterior del edificio de la Universidad de Cantabria: cúpula occidental de metal oscuro con nervios, tambor acristalado, cuerpo de piedra de Gamazo, ventanas corridas, columnas, escalera exterior, patios de luz y cubiertas escalonadas. Se incorpora el borde ajardinado de acceso, con los tramos de seto, muretes y barandilla que se ven en las imágenes de referencia. No se ha modelado el interior ni el monumento, que queda fuera de esta ficha. No se añaden vehículos.

## Fuentes y alcance

- [Universidad de Cantabria, Planetario](https://web.unican.es/centros/nautica/planetario): emplazamiento occidental y foto del tambor y la cúpula. Los 8 m que indica la ficha describen la cúpula interior; la exterior se ajusta a la huella circular de Catastro, de unos 13,4 m de diámetro.
- [Red de Patrimonio Industrial](https://redpatrimonioindustrialcantabria.org/portfolio-item/planetario-de-la-escuela-de-nautica-uc/) y [vistas exteriores desde Gamazo y Castelar](http://loqueseveyoye.blogspot.com/2012/11/planetario-de-la-universidad-de.html): perfil de la cubierta metálica, línea del tambor, huecos y bandas de piedra. [Fotos del jardín de entrada](https://loqueseveyoye.blogspot.com/2010/10/monumento-al-marino-mercante.html) precisan la escalera y sus parapetos.
- [Ortofoto PNOA, IGN/SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG%3A25830&BBOX=435984%2C4812495%2C436134%2C4812585&WIDTH=1500&HEIGHT=900&FORMAT=image%2Fpng) y Catastro `6327001VP3162E`: cinco partes y centro de la cúpula en XZ `(817.56,-92.0)`. Geometría y cotas reconstruidas para jugar, no levantamiento de obra.
- Se retiran exclusivamente los triángulos nativos del edificio. No se cambian sus POI, el Palacio de Festivales, carreteras, terreno ni pavimento nativo. Se deja el acceso exterior caminable y el edificio cerrado por sus puertas, sin visitas interiores.

## Reproducir

```sh
python pipeline/landmarks/nautica_planetario.py
godot --headless --path game --disable-render-loop --fixed-fps 120 \
  --script res://scripts/tests/PlanetarioSmokeTest.gd
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility \
  --script res://scripts/tests/PlanetarioCapture.gd -- despues aerea,gamazo,castelar,patio,acceso
```
