# Calle Hernán Cortés

Corredor comercial de unos 700 m entre San José y Casimiro Sainz. La mejora añade 165 frentes exteriores sobre el Catastro existente: portales, escaparates, balcones de forja y galerías acristaladas. Los comercios son genéricos y no se han modelado interiores. No se cambian las plantas ni las cubiertas de los edificios vecinos, ni se sustituyen los modelos de Mercado del Este, Casa Pombo, plaza de Pombo o Cañadío.

El tramo occidental y la llegada a Puertochico tienen adoquín; el eje central conserva el asfalto y los cruces existentes. Al norte de Pombo se prolonga la superficie peatonal sin sustituir la plaza ni su paso hacia Cañadío. Se añadieron losas junto a los portales, bolardos, alcorques y una terraza representativa en el extremo este. La capa de adoquín se eleva 7 cm sobre el asfalto original, dentro de la altura de los bordillos existentes: en la prueba de control el jugador se frenaba en una junta del suelo base; la nueva capa continua elimina ese atasco. El trazado y el carril original se conservan debajo de la mejora.

## Reproducción y comprobación

- `python pipeline/landmarks/hernan_cortes.py` (NumPy, Pillow y Shapely 2.1+).
- `python pipeline/sync_game_assets.py --mode link`
- `godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HernanCortesSmokeTest.gd`
- `CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/HernanCortesCapture.gd -- hernan`

La captura aérea y la ortofoto PNOA Máxima Actualidad del Instituto Geográfico Nacional tienen el mismo encuadre, al norte: EPSG:25830 `434842,4812450,435577,4812615`. Para el aspecto de calle se consultaron las vistas públicas desde los números 1, 11, 35 y 63 y la [vista aérea del eje](https://www.google.com/maps/@43.46289,-3.80103,420m/data=!3m1!1e3), además del [paseo monumental y comercial municipal](https://turismo.santander.es/que-hacer/paseos-por-santander/santander-monumental-y-comercial). El montaje no redistribuye fotogramas de Street View.

## Corrección parcial

Se retiran los cinco frentes que quedaban visibles con F1. Se conservan temporalmente los cuatro grupos de suelo y sus colisiones: retirarlos sin corregir primero la solera del Mercado deja bloqueada la calzada llana de San José en sentido este. No se ha cambiado la calzada original ni el movimiento. Los 24 bajos comerciales quedan como recursos sin colocación.
