# Los Raqueros · Paseo Pereda

Recreación estilizada en bronce del [monumento de José Cobo Calderón](https://turismo.santander.es/que-hacer/paseos-por-santander/ruta-raquera). De oeste a este: figura de pie, saltador sobre el agua, sentado en el borde y sentado sobre un noray. La composición se midió sobre [PNOA](https://www.ign.es/wms-inspire/pnoa-ma) en EPSG:25830 (`435395,4812390,435467,4812462`) y se comprobó desde [ambos extremos del paseo](https://tufotodesantanderengrande.es/cantabria/fotos-monumento-raqueros-santander/). El punto OSM 2422676938 sitúa el conjunto, no cada figura. Las poses y la pátina se modelaron para el juego, sin copiar las fotos como textura.

El monumento se monta sobre el cantil de Pereda, sin modificar su solado, terreno ni calle. Un noray genérico de la fila anterior se aparta del grupo. Las tres figuras del lado del paseo usan colisiones compactas; el saltador no crea una plataforma sobre el agua.

```sh
python -m pip install scikit-image
python pipeline/landmarks/los_raqueros.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LosRaquerosSmokeTest.gd
CAPTURE_DIR=/tmp/raqueros godot --path game --rendering-method gl_compatibility --script res://scripts/tests/LosRaquerosCapture.gd -- final normal
```

Paso comprobado a pie en ambos sentidos; rayos a los tres colliders, rayos de apoyo al cantil, ausencia de obstáculo invisible sobre el saltador, F1/F5 sin duplicar y descarga/recarga del chunk. No incluye la dársena de Molnedo.
