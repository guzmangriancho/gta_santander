# Calle Hernán Cortés

Corredor de unos 700 m entre San José y Casimiro Sainz. La revisión retira cinco frentes decorativos, cuatro grupos de suelo añadido y sus colisiones: competían con el edificio y suelo originales y los frentes no obedecían a F1. Se conservan las tres piezas de mobiliario, el Catastro y los datos originales de calzada y acera. Los bajos comerciales se guardaron como 24 módulos reutilizables sin instancias propias en el mapa.

Se compararon las vistas normales y con F1 de San José, Bailén, Sautuola, Pombo, Pancho Cossío, Eduardo Benot, Lope de Vega, La Gándara y Puertochico. La retirada reveló la junta original de la calzada de San José que la capa de piedra ocultaba. La solera del Mercado del Este, que empezaba sobre la calzada llana, se recortó al borde exacto de la calzada nativa y se retranqueó siguiendo las cotas nativas de calzada y acera, con una rampa a ras en la puerta oeste: las diez rutas pasan sin tocar la calzada original ni el controlador.

## Reproducción y comprobación

- `python pipeline/landmarks/hernan_cortes.py` (NumPy, Pillow y Shapely 2.1+).
- `python pipeline/sync_game_assets.py --mode link`
- `godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HernanCortesSmokeTest.gd`
- `CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/HernanCortesCapture.gd -- hernan`

La captura aérea y la ortofoto PNOA Máxima Actualidad del Instituto Geográfico Nacional tienen el mismo encuadre, al norte: EPSG:25830 `434842,4812450,435577,4812615`. Para el aspecto de calle se consultaron las vistas públicas desde los números 1, 11, 35 y 63 y la [vista aérea del eje](https://www.google.com/maps/@43.46289,-3.80103,420m/data=!3m1!1e3), además del [paseo monumental y comercial municipal](https://turismo.santander.es/que-hacer/paseos-por-santander/santander-monumental-y-comercial). El montaje no redistribuye fotogramas de Street View.

Resuelta la excepción llana: la ruta de San José cruza completa en ambos sentidos. El bloqueo era la solera añadida del Mercado sobre la calzada, no la calzada nativa. No se ha modificado el controlador ni la calzada original.
