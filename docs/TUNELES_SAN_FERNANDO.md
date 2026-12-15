# Túneles de San Fernando (Cuatro Caminos y calle Burgos)

Generador rectangular `pipeline/tunnels/box_bore.py` con configuraciones `pipeline/tunnels/sites/cuatro_caminos.json` y `calle_burgos.json`. Usa la misma triangulación y escritura de mallas que el sistema de Centro Botín y el ajuste de empalmes `portal_grade.py`. El techo no se recorta: la calzada y la superficie cubierta se conservan, y solo se retiran malla de carretera y cimentaciones por debajo del gálibo.

- Cuatro Caminos (OSM [4876120](https://www.openstreetmap.org/way/4876120)/[4876122](https://www.openstreetmap.org/way/4876122)): ejes y bocas según OSM y ortofoto PNOA; rasante y gálibo estimados para el juego. La rotonda del Zodiaco y sus pasos superiores quedan intactos.
- Calle Burgos (OSM [4336686](https://www.openstreetmap.org/way/4336686)): sección en cajón de 9,40 m y gálibo de 5 m, rampas de 120 m (San Fernando) y 81,5 m (Jesús de Monasterio), longitud cubierta 520 m según el proyectista ([WSP](https://www.wsp.com/es-es/proyectos/tunel-urbano-remodelacion-centro-santander)); paramentos de ladrillo caravista y techo de madera como en la foto del proyecto. La rasante es estimación del juego, no levantamiento.

Pruebas: `godot --headless --path game --fixed-fps 120 --script res://scripts/tests/TwinBoreSmokeTest.gd -- cuatro_caminos` (igual para `calle_burgos`) y `res://scripts/tests/CuatroCaminosSmokeTest.gd` para la rotonda y los pasos superiores. El generador falla si el empalme no encuentra asfalto receptor, si el escalón junto a la unión supera 35 mm/0,1 m o si el techo sobresale del terreno.
