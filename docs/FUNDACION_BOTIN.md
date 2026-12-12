# Sede histórica de la Fundación Botín

Calle Pedrueca 1, esquina con Marcelino Sanz de Sautuola. No es el Centro Botín del muelle. Se recrean los dos frentes del inmueble 5128212VP3152G (Catastro, 1920, chunk `c_28_12`). La fachada incorpora basamento de piedra, portal de reja, balcones, alero, relieve de esquina y banderola. Se mantienen la acera peatonal de la esquina y los árboles. La revisión retira el cruce de adoquines añadido y desmonta el frente decorativo, que se conserva como recurso sin instancias. Se mantienen cubierta, volumen y colisión existentes. No hay interior; la decoración y los árboles se han simplificado.

## Pruebas y reproducción

- `python pipeline/landmarks/fundacion_botin.py`
- `python pipeline/sync_game_assets.py --mode link`
- `godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/FundacionBotinSmokeTest.gd`
- `CAPTURE_DIR=/tmp godot --path game --rendering-method gl_compatibility --script res://scripts/tests/FundacionBotinCapture.gd -- fundacion`

Se vuelve a la fachada original con su sistema habitual. La acera peatonal conserva su colisión.

Fuentes: [Fundación Botín, sedes](https://fundacionbotin.org/sedes/), fotografía oficial de la fachada, parcela del Catastro, ortofoto PNOA Máxima Actualidad del IGN (EPSG:25830, `434957,4812540,435037,4812620`) y vistas de calle de agosto de 2026 y mayo de 2023 (panoramas `stcP_ZvIRYrfNCAIZH4rxg` y `TlJWOE1EWqXnXMwh0ipVQw`).
