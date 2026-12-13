# Plaza de Toros de Cuatro Caminos

Reconstrucción del anillo completo del coso en `c_25_10`: huella poligonal con cuerpos salientes, paredes blancas con remates ocres, arcos de herradura, puertas y ventanas de madera, tejado anular de teja, ruedo abierto, tendidos y arquería interior. La decoración interior y los signos de las ganaderías son aproximaciones, no reproducciones exactas. El anexo oriental sigue siendo nativo. No hay cambios en calzada, marcas, aceras, terreno ni grafo de caminos. Las únicas superficies nuevas son parte del edificio.

## Causas y cambios

- La ortofoto confirma tres huellas separables en la referencia `3321001VP3132A`. El anillo y el cuenco se representaban juntos como un volumen macizo que tapaba el ruedo. Se retiran 820, 820 y 410 triángulos de los tres grupos afectados de GTAB; se preservan la pieza oriental y los triángulos compartidos. Se excluyen del generador automático de fachadas y oclusores solo las piezas 1 y 2.
- El ruedo mide unos 51 m de diámetro, de acuerdo con el operador y la ortofoto, no 50 m de radio como indica una ficha turística. La superficie se ajusta a la cota mínima que deja el terreno original por debajo. Las gradas usan colisión continua y una entrada norte para jugar; la apertura permanente de esa portada es una decisión de juego, no una afirmación de acceso público ni del uso real de la puerta.
- Se ajustó el color de la arena para eliminar las bandas repetidas de la primera versión. Se cerraron por debajo los peldaños para que el terreno no asomara entre contrahuellas. Se conservaron las aceras y bordillos actuales aunque sus texturas y pendientes no coincidan con las reales.
- La huella visual queda a 0,178 m de la calzada, y la de colisión a 0,258 m. La distancia a marcas es 3,668 m y 3,731 m respectivamente. No se cambia la aproximación desde la calle para ganar espacio.

## Comprobación

`PlazaTorosSmokeTest.gd`: entrada y salida norte 31/31 puntos cada una, con un salto cada vez; travesía del ruedo 15/15, sin saltar; subida de un tendido 10/10, sin saltar. Rayos comprueban el hueco de la cubierta hasta el suelo del ruedo, el ID de colisión de edificio, la entrada y el anexo nativo. F1 activa y desactiva el edificio con el mapa base; seis pares antes/después con edificios apagados son idénticos píxel a píxel. F5 y descarga/recarga de chunk no duplican instancias. No se probaron todos los accesos o localidades: la entrada verificable es la norte.

`PlazaTorosCapture.gd`: aérea ortográfica de 210 m de altura de encuadre, vistas de calle y desde el tendido. Satélite de Google y Street View de Jerónimo Sainz de la Maza y Montevideo como referencias visuales; para la comparación solo se utiliza la ortofoto del IGN.

- [Operador de la plaza: diseño y diámetro](https://plazadetorosdesantander.com/sobre-la-plaza/).
- [Historia del coso: polígono, arcos y tendidos](https://toros-santander.es/la-plaza/historia).
- [Ortofoto del IGN, PNOA / SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=433061,4811795,433273,4812005&WIDTH=1060&HEIGHT=1050).
