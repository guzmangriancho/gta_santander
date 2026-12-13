# Glorieta de Cuatro Caminos y esfera del zodiaco

Se añaden dos objetos dentro de la isleta nativa: la esfera armilar metálica con anillos inclinados, doce signos, globo interior y rocas, y el conjunto de setos radiales, flores y cuatro arbolitos. La geometría de la escultura y los signos son aproximaciones hechas a mano, no copias de la obra. Los grupos vegetales siguen la ortofoto, adaptados al mapa base. No es una fuente. No se cambian terreno, edificios, fachadas, bordillos, pavimento, marcas ni grafo vial.

## Causas y geometría

- La glorieta y el túnel se pisan en planta. No se debe interpretar toda la malla GTAR del grupo 0 como calzada a nivel de calle. Clasificamos los triángulos con su altura respecto al terreno y, en el solape bajo la isleta, comparamos las alturas reales de sus planos en XZ. La plantación queda a un mínimo de 3,471 m de la calzada superficial y las marcas, y 2,300 m de aceras y senderos. Donde se proyecta sobre el túnel, el punto más bajo de cada triángulo queda al menos 4,198 m sobre la calzada del túnel. La esfera y su colisión no caen sobre la proyección del túnel.
- Solo la esfera incluye colisión. Tiene un pedestal y un volumen superior simplificado que no permite atravesar la escultura. La colisión no sale de la isleta. Los setos, las flores y los arbolitos se apoyan en el terreno sin cubrirlo con otra capa. No se añaden objetos en aceras ni cruces.
- La primera vista de detalle mostraba hueco entre la roca y los aros, y partes de los signos se perdían contra la banda. Se subió el apoyo superior, se añadió la fijación y se separaron las líneas de los signos de la superficie. En la segunda toma, un árbol tapaba la pieza en primer plano. Se cambió la cámara, no la posición del árbol, que no impide ver la esfera desde las cuatro llegadas.
- El grafo tiene dos aristas de túnel, OSM 4876120 y 4876122. El teletransporte normal del coche mira desde 8 m por encima y puede colocarlo en la calle que pasa arriba. Además, el extremo exacto de cada arista cae en una costura donde falló el rayo. La prueba coloca el coche directamente sobre la calzada inferior, dentro de cada arista. Por tanto cubre el tramo interior, no certifica los empalmes de los portales.
- La vuelta por el paso norte no franqueaba un canto nativo: el actor avanzaba unos milímetros por instante y el detector de atasco no disparaba el salto. Se corrigió la tolerancia del banco de prueba, no el controlador ni el bordillo. En el mapa base y en la versión nueva se necesita un salto en cada uno de los dos sentidos en oeste, norte, Alta y sur; en Vargas se completa sin saltar. No es una certificación de accesibilidad ni de todos los cruces.

## Comprobaciones

`CuatroCaminosSmokeTest.gd`: coche real del juego, guiado mediante entradas, completa una vuelta por las diez aristas superficiales (45/45 puntos) y los dos tramos interiores del túnel (30/30 y 31/31). Detecta la colisión de carretera en los 46, 31 y 32 puntos de cada trazado. Cinco pasos nativos comprobados con el actor a pie en ambos sentidos. Los trece recorridos coinciden en puntos, saltos, apoyo (a pie), tiempos y cotas del coche con el control sin la zona cargada. No prueba tráfico simulado simultáneo con peatones.

El inspector devuelve `cuatro_esfera` a tres alturas. F1 esconde y vuelve a mostrar ambos objetos junto con los edificios; seis pares antes/después con edificios apagados son idénticos píxel a píxel. F5 repone los dos objetos sin duplicarlos, igual que descargar y volver a cargar `c_25_11`.

`CuatroCaminosCapture.gd`: aérea ortográfica con norte arriba, cuatro llegadas y detalle. Google Maps y Street View se usaron como referencias visuales; la comparación solo incorpora fotogramas del juego y la ortofoto del IGN.

## Referencias

- [Descubre Santander: Cuatro Caminos](https://descubresantander.es/itinerario-entorno-de-la-alameda-de-oviedo/cuatro-caminos/).
- [Escultura urbana: esfera armilar](https://www.esculturaurbanaaragon.com.es/cantabria48.htm).
- [Ortofoto del PNOA, IGN / SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=433052,4811970,433282,4812160&WIDTH=1150&HEIGHT=950).
