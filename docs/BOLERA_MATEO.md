# Bolera Municipal Mateo Grijuela

## Referencias y alcance

- [Ficha municipal de Deportes](https://www.santanderdeportes.com/static.php?c=13): bolera cubierta de bolo palma en C/ Gerardo Diego s/n, graderío para 1.500 personas, sede de la Peña Bolística Peñacastillo. [DóndePuedo](https://dondepuedo.es/lugar/bolera-mateo-grijuela/) resume el encargo del Instituto Municipal de Deportes, fin de obras en 2001, cubierta de madera laminada y vidrio y tres accesos.
- Fotos exteriores de [Madera de Ser](https://maderadeser.com/informacion/boleras/bolera/mateo-grijuela/) (gable de ladrillo visto y vidrio, zócalo azul) y aérea de [El Diario Montañés](https://s1.ppllstatics.com/eldiariomontanes/www/multimedia/2024/07/18/mateo-grijuela.jpg). Interior de Google Maps (agosto de 2019): arcos de madera laminada, franja azul de tiros con círculos, gradas azules y caja al fondo. Street View: fachada norte y acceso oeste en julio y agosto de 2026, zócalo y puerta inferior en noviembre de 2022. Ortofoto PNOA (IGN / SCNE, CC BY 4.0), EPSG:25830, `431390,4811650,431542,4811804`, mismo encuadre en la comparativa.
- Dimensiones del corro del [Reglamento de Bolo Palma 2022](https://maderadeser.com/content/uploads/2023/bolo-palma-reglamento-de-juego-2022.pdf), artículos 7 a 11: 34 × 8 m, birle de 12 m, caja de 1,351 m, nueve estacas a 0,65 m y emboque; marcas de tiro de 12 a 20 m sobre la franja.

## Kit reutilizable y construcción

`pipeline/landmarks/bolo_palma_kit.py` genera el corro reglamentario (arena, franja de tiros, caja, estacas, bolos y emboque, tablones con huecos de paso), gradas escalonadas con asientos y escaleras jugables, y arcos de madera laminada sobre cualquier perfil de sección. Sirve para la Bolera de Cueto y otras. `pipeline/landmarks/bolera_mateo.py` ajusta el kit al recinto: huella y orientación de Catastro, sección asimétrica con faldón norte opaco y barrido acristalado al sur, gabletes de ladrillo y vidrio, zócalo azul que sigue la pendiente, tres respiraderos por gable, rótulo y tres claraboyas.

Las piezas nativas de Catastro `2319001VP3121G` eran volúmenes genéricos de 5 y 8,5 m. Se retiraron solo 132 triángulos GTAB de esa referencia; se conservó su registro y se excluyó de la fachada automática al ser reconstrucción integral. Separación mínima respecto a calzadas, marcas y senderos: 0,539 m visible y 0,735 m de colisión. Los accesos este y oeste son rampas del propio edificio apoyadas en el terreno nativo; no se tocó GTAP, GTAR ni el grafo de calles. Las gradas tienen colisión continua en las escaleras y los tablones dejan paso en los huecos de las escaleras.

Causas corregidas en iteración: el primer ajuste de Catastro dejaba el alero sur y los canalones sobre la acera (se retranqueó 0,6 m); la cámara interior inicial quedaba bajo el zócalo; los dígitos de la franja se rotaron para leerse desde el tiro; un banco del fondo bloqueaba el paso del acceso oeste y se desplazó al borde.

## Comprobaciones

- Godot 4.6.1, 120 FPS fijos: acceso nativo este-oeste 53/53, Calle Gerardo Diego 39/39 y acera norte 61/61, en ambos sentidos, con los mismos frames y saltos que el control (un único salto preexistente en la acera norte en sentido inverso). Accesos oeste y este al interior y subida del corro a la grada sur por la escalera, ida y vuelta sin saltar.
- Colisiones con ID `bolera_mateo_recinto` en suelo del corro (cota 29,72), zócalo sur y gablete; puerta oeste abierta sin colisión; terreno nativo intacto bajo el acceso oeste. F1 oculta y repone el conjunto; aérea, exterior, entrada y corro idénticas píxel a píxel entre control y final en F1. F5 y descarga/recarga sin duplicados.
- Construcción: `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/bolera_mateo.py --trim-native` desde datos nativos, luego `python pipeline/sync_game_assets.py --mode link`. Si el GTAB ya está recortado, regenerar sin `--trim-native`. Escenas: `BoleraMateoSmokeTest.gd` y `BoleraMateoCapture.gd`.
