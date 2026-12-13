# Alameda de Oviedo

Dos alineaciones de plátanos y bancos verdes entre San Fernando y Vargas, desde Cuatro Caminos hacia Numancia. La referencia aérea muestra dos tramos separados a la altura de Perines y Alceda. Los troncos moteados, las copas de varios lóbulos y los bancos verdes con patas curvas de fundición se reconstruyen como objetos independientes, no como superficies del paseo. Las posiciones y la densidad son aproximadas; se han ajustado a las franjas de terreno disponibles en el juego. Los parterres, quioscos, pavimentos y fachadas no forman parte de esta intervención.

## Geometría y causas

- El paseo cruza `c_25_11` y `c_26_11` por x = −1692. Hay 51 objetos en el primero y 52 en el segundo: 80 plátanos de cuatro variantes y 23 bancos. Se dejan huecos en las entradas, los pasos laterales y el cruce central. No se escribe en GTAR, GTAP, terreno, edificios ni grafo.
- `pipeline/landmarks/alameda.py` comprueba las huellas bajas de los objetos contra GTAR (calzada y marcas, mínimo 2,996 m) y las aceras GTAR y senderos GTAP (mínimo 0,317 m); ninguna intersección. Las ramas y copas no llevan colisión. Los apoyos del banco se hunden unos centímetros para que no floten en la pendiente.
- La prueba inicial del tramo este usaba una recta aproximada. Esta rozaba un canto lateral elevado del GTAP en dirección a Numancia. Se sustituyó el trazado de prueba por los puntos de la senda nativa OSM 276005162, sin cambiar la geometría ni el controlador. Ambas direcciones pasan por el centro de la senda sin saltos.
- La travesía recta completa queda bloqueada por un canto de `ColPedestrian` en el enlace central si no se salta; ocurre también antes de añadir los objetos. El salto normal permite cruzar en ambos sentidos. Dos enlaces laterales probados también requieren un salto en la dirección de vuelta al paseo; los viajes de salida no. Esto no verifica accesibilidad sin salto para todos los pasos ni una ruta por todos los bordillos.
- En la primera captura las copas parecían bloques oscuros y el encuadre del banco quedaba lejos. Se ajustaron variación y normales de copa, se redujo el contraste de la corteza y se cambió el encuadre occidental para poder revisar ambos bancos sin tapar la senda.

## Comprobación reproducible

`AlamedaSmokeTest.gd`: 23/23 puntos por sentido en el tramo oeste y 38/38 en el este, sin saltos. Travesía completa 47/47 por sentido con un salto normal cada vez. También se probaron dos conectores laterales en los dos sentidos (OSM 261253589 y 1370280117). Diez recorridos coinciden en puntos, apoyo final, saltos y tiempos con y sin colisión de los objetos. Todos los troncos y bancos pasan la prueba de ID del inspector. F1 conmuta las instancias con los edificios, F5 recompone las dos zonas sin duplicar y el streaming descarga y repone ambos chunks. Las cinco vistas F1 antes/después son idénticas píxel a píxel.

`AlamedaCapture.gd`: aérea ortográfica con norte arriba y cuatro vistas a pie. La comparación entregada usa la ortofoto del IGN y dos vistas a pie del juego. Google Maps se inspeccionó como referencia, no se reprodujo en la imagen final.

## Referencias

- [Ayuntamiento de Santander, jardinería de la Alameda](https://www.santander.es/content/alcaldesa-anuncia-plan-integral-mejora-jardineria-alameda).
- [Descubre Santander, Alameda de Oviedo](https://descubresantander.es/parques-de-santander/alameda-de-oviedo/).
- [Google Maps, panorama occidental](https://www.google.com/maps/@43.4593426,-3.823324,3a,75y,250h,91t/data=!3m7!1e1!3m5!1sCIHM0ogKEICAgIDqo9r8AQ!2e10!6shttps:%2F%2Flh3.googleusercontent.com%2Fgpms-cs-s%2FAM4Q-U9A8Tq1wg-2l4_YwL37C-d-hRJBGqsqLZM9dk_Rr8qNQ-BLSZc52yxnkUF0U8K0QODRmnV--pPttEgrdq2XyZ6jEQtkOp3FD9dRlAu3YrG3B9M3jbL309zlgoeaZNpSKgZGhb-s%3Dw900-h600-k-no-pi-1-ya325-ro0-fo100!7i10752!8i4708?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D).
- [Ortofoto PNOA, IGN / SCNE, CC BY 4.0](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=433142,4812010,433882,4812380&WIDTH=1480&HEIGHT=740).
