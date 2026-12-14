# Enlaces de autovía a distinto nivel

El generador lee las aristas de OSM del grafo existente y una ficha local. La ficha define ejes, sentido, empalmes, cotas del tablero, apoyos, anchos y longitudes de los carriles auxiliares. No traslada la geometría de El Alisal a otro enlace. Las estaciones de rasante y las longitudes de cuña se ajustan a la ortofoto y a la malla de cada sitio; son valores de diseño del juego, no de obra. La primera ficha conserva las glorietas y carreras principales de la S-20. Los pavimentos de rodadura se recortan por huella y por altura para mantener separados los dos niveles.

```sh
python -m pipeline.interchanges.build pipeline/interchanges/sites/s20_alisal_corban.json --base /ruta/copia-limpia
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/InterchangeDriveTest.gd -- s20_alisal_corban
```

La prueba recorre el tablero, los cuatro ramales y la autovía bajo el puente. También prueba el gálibo del juego y la colisión de los carriles auxiliares. No regenera el grafo viario ni el terreno.

## Puente atirantado del acceso norte al PCTCAN

`stayed_bridge.py` conserva los dos ejes de avenida de Severo Ochoa. Su ficha toma las dimensiones generales de la constructora: tablero de 22 m, mástil de 30 m, nueve tirantes de vano y dos grupos de seis retenidas. Los anclajes, el perfil de la superficie y los estribos son aproximaciones del juego. No añade ramales en la S-20.

```sh
python -m pipeline.interchanges.stayed_bridge pipeline/interchanges/sites/s20_pctcan.json --base /ruta/copia-limpia
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/InterchangeDriveTest.gd -- s20_pctcan
```
