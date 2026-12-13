# Pasos inferiores de carretera

`sites/centro_botin.json` es la primera ficha. El código común combina dos calzadas de un paso inferior de vano único. No convierte automáticamente los túneles de OSM, ni presupone que un túnel peatonal o con dos tubos tenga la misma sección.

1. Verificar los dos accesos y el trazado con ortofoto y fotos a nivel de calle. Registrar en la ficha los tramos del grafo y su orden, sentido, longitudes, sección, guías de boca y fuentes. Un cambio de eje requiere comprobar carriles, muros y accesos laterales.
2. Fijar qué alturas están medidas y cuáles son aproximaciones de diseño. Revisar a mano las guías de los muros, tapa y rampa de cada boca. El relieve de superficie no mide la solera bajo cubierta.
3. Exportar a `--base` los chunks y los recursos locales que se recortarán, desde una revisión limpia antes de aplicar el propio túnel. La salida `--root` es una copia de trabajo, no la rama publicada. Para dos túneles que comparten un chunk, la entrada de cada obra debe conservar las correcciones de la anterior; el generador rechaza superponer otro túnel en un chunk ocupado para no sobrescribir el contorno. En ese caso se deben combinar las máscaras y producir un único fichero. No ejecutar la misma ficha sobre sus resultados como base.

```sh
python -m pipeline.tunnels.build pipeline/tunnels/sites/centro_botin.json --base /ruta/base-limpia
```

Dependencias de generación: Python 3, NumPy, Shapely 2.1 o posterior. Las mallas resultantes no necesitan Python en juego. El contorno opcional `GTCT` corta los triángulos originales siguiendo el muro, con las cotas originales fuera de la abertura. Se deja intacta la rejilla `GTAT` y su mapa de alturas para consultas de terreno; no se usa ninguna de ellas como colisión dentro del recorte. Un contorno se usa tanto cerca como en transición, y como colisión cerca. El mapa general de superficie no se rehornea.

La ficha también produce itinerarios de prueba. Comprobar ambos sentidos, la colisión en cubierta y calzada, y volver a comprobar la boca a altura de coche y en cenital con luz diurna. Los recortes de la malla del mar y la física de agua del coche usan la misma región seca; la cota del mar no cambia.

```sh
godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/RoadTunnelSmokeTest.gd -- centro_botin
```

En el Centro Botín se conservan los Jardines de Pereda encima. No se reconstruye la entrada al aparcamiento de Alfonso XIII ni se usa para llegar de una boca a la otra. El gálibo de diseño es de 5 m; la cota de la calzada interior es estimada.
