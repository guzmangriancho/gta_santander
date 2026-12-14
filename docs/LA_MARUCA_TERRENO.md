# La Maruca: bajío rocoso al pie de la punta

La ortofoto PNOA del IGN-SCNE (CC BY 4.0) y MDT05 sitúan un bajo rocoso al oeste de la punta. En la malla del juego había losas con cota MDT05 entre 1 y 2 m hundidas hasta -6 m. Se modificaron 122 nodos de la malla nativa y su colisión, dentro y junto al polígono trazado a mano en el marco de 700 m con origen (-3200, -2180). El banco se conserva irregular, con agua entre losas. Se añadió roca y espuma a 23_03 sin sustituir el canal de arena.

La orilla de La Maruca (OSM 28951920, ODbL) no se expande a partir del polígono completo: abarca zona intermareal. No se modificaron sus cotas, los caminos ni las construcciones. MDT05 a 5 m no da batimetría.

Reproducción desde el padre de este commit: `python3 pipeline/pilots/playas_costa_quebrada.py maruca --base HEAD`.
Verificación: `godot --path game --headless --script res://scripts/tests/MarucaSmokeTest.gd` (9 comprobaciones incluyendo hueco de agua, altura y recarga).
