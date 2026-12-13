# Antiguo Banco de España

Recreación exterior completa de la parcela `4925701VP3142F`, en Alfonso XIII, junto a Correos y la catedral. No es el Banco Santander del arco. Tiene tres pisos, esquinas redondeadas, molduras y zócalo, arcos enrejados, columnas dobles, balaustrada y cubierta gris con lucernario. Escudo, rejas y cubierta simplificados. No incluye exposiciones, interior ni vallado temporal de obra. La entrada queda cerrada. El entorno conserva el suelo y los árboles de origen, incluido el césped del mapa donde la ortofoto muestra superficie pavimentada.

Se sustituyen 436 triángulos de la parcela sin alterar vértices, grupos, terreno, pavimento, calles, marcas ni movimiento. La proyección de los triángulos de la malla final y de la colisión deja como mínimo 7,065 m y 7,473 m, respectivamente, hasta las calzadas nativas GTAR. Se corrigió una ranura visible entre cornisa y cuerpo haciendo que las molduras se solapen por dentro con el edificio, sin caras coplanares a la vista. Las primeras cámaras a pie se metían dentro de las copas de los árboles originales; se recolocaron las cámaras, no los árboles.

`PYTHONPATH=pipeline/landmarks python pipeline/landmarks/banco_espana.py --trim-native` (NumPy, Pillow y Shapely 2.1+), seguido de `python pipeline/sync_game_assets.py --mode link` e importación en Godot. `BancoEspanaSmokeTest.gd`: recorridos a ambos lados en los dos sentidos, colisión del portal y fachada norte, F1 y recarga sin duplicados. `BancoEspanaCapture.gd`: aérea y dos vistas a pie, también con `f1`.

Referencias visuales (no redistribuidas): [fachada principal desde Pereda](https://www.verpueblos.com/cantabria/cantabria/santander/foto/1233579/) y [esquina en noviembre de 2026](https://www.eldiariomontanes.es/santander/obras-centro-reina-sofiaarchivo-lafuente-falta-remates-20261129072830-nt.html). La ortofoto PNOA del IGN/SCNE (CC BY 4.0) utiliza EPSG:25830, `434715,4812266,434795,4812346`, 80 × 80 m, norte arriba, equivalente al centro del juego `(-437,134)`. No se ha comprobado la fecha de vuelo.

## Piloto de suelo urbano

Se añade material de losas solo al terreno que aparecía verde en dos
franjas peatonales laterales. La máscara cubre unos 561 m² a media opacidad
mínima, de los que parte queda bajo el pavimento nativo. La ortofoto se usó
para trazar, no se guarda en el juego. Se preservan el jardín, el arbolado,
las calzadas, la malla de aceras y todas las colisiones. El verde que queda
junto a la base del banco no se sustituye indiscriminadamente.

Referencia: [recorte PNOA, IGN/SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434704,4812252,434818,4812352&WIDTH=912&HEIGHT=800), sin fecha de vuelo verificada. Regenerar con `python pipeline/pilots/suelo_urbano_centro.py`; comparar `BancoEspanaCapture.gd` con y sin `paving-control`.
