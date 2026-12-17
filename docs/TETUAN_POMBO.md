# Antiguo túnel de Tetuán: mejora localizada (mapa actual y decorado separado)

## Referencias y alcance

- Pasaje peatonal y ciclable Tetuán / Grupo Las Canteras a Joaquín Costa. Eje existente [OSM 423610106](https://www.openstreetmap.org/way/423610106), accesos [oeste 789295476](https://www.openstreetmap.org/way/789295476) y [este 1041385195](https://www.openstreetmap.org/way/1041385195). Chunks `c_31_12`, `c_31_13` y `c_32_13`. No es el túnel de tráfico Puertochico–Los Delfines.
- [Ayuntamiento de Santander, reapertura 2022](https://www.santander.es/content/santander-recupera-infraestructura-historica-apertura-del-tunel-del-tren-pombo): cinco apartaderos, vestigios del apeadero, iluminación LED y, en El Sardinero, pozo de 10,80 m de diámetro interior y falso túnel de 40 m.
- [Fotos a pie, Escenas de Santander, junio de 2022](https://escenasdesantander.blogspot.com/2022/06/el-tunel-de-tetuan.html): ambas bocas, sillería y ladrillo, refugios, pilotes del pozo y escudo fechado. Las imágenes se miraron como referencia, no se usaron como texturas. El escudo es una interpretación del relieve fotografiado, no una restitución epigráfica. La guía de [Rutas por Cantabria](https://www.rutasporcantabria.com/antiguo-tunel-de-tetuan.html) confirma la separación entre boca original y prolongación moderna.
- [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma), [condiciones de uso](https://www.ign.es/web/politica-datos): ventana 436130/4812805 a 436550/4813225 (EPSG:25830), norte arriba, misma ventana de juego. Desde arriba los árboles ocultan parte del acceso; no se deduce la geometría subterránea de la ortofoto.
- [Carmen Gil de Arriba, revista TST (2016)](https://asihf.org/wp-content/uploads/2024/03/articulo31_04.pdf) y [Spanish Railway](https://www.spanishrailway.com/tranvia-a-vapor-del-sardinero-santander/): ancho de la línea de Pombo de 1,030 m antes de la reforma; se modela entre caras internas de las cabezas. Sección del carril, traviesas y balasto son una recreación, no piezas medidas.

## Juego actual

Conserva los tres anclajes, el eje, el desarrollo vertical, los accesos, la malla vial, sus marcas y el terreno. Añade coronación y escudo en el oeste, sillería y escudo en el portal este; bóveda por tramos de caliza, ladrillo y arenisca, barras LED y cinco pequeños huecos con fondo físico. Las posiciones individuales de los huecos, el relieve de la piedra y los límites de los tramos no están levantados. La envolvente de circulación no se estrecha por las dovelas. El pavimento aclara solo vértices GTAP existentes; la posición, normal e índice de cada vértice quedan intactos.

En El Sardinero se mantienen sin cambios la cubierta existente, el talud y el paso superior jugable. El arco histórico recibe sillería y detalle, pero la galería existente le tapa parte del remate desde la ruta normal: el pozo estrecho del primer ensayo no forma parte de esta entrega. El estudio de un círculo de 10,80 m en el eje actual coincidía con 49,22 m² de calzada menor y acera, con centro de prueba, no topográfico. No se corta ni mueve esa calle.

## Pozo actual a escala, solo para rodaje

`fuentes_assets/santander_stories/tetuan/pozo_sardinero.glb`, metadatos JSON y montador `game/scripts/filming/TetuanSardineroSet.gd`. La malla tiene 10,80 m entre caras interiores de pilotes en los ejes principales y 11,00 m desde la cota de solera hasta la coronación del anillo. Posición, cota absoluta, cantidad de pilotes, remates y diámetro de los pilotes individuales no son un levantamiento. Origen propio a ras de solera (x=0, z=0); la boca histórica se coloca en el set hacia −Z y la galería moderna hacia +Z. Incluye anillo de pilotes, barandilla, plaza, embocadura de piedra y un tramo de 12 m de galería como retorno del decorado. El fondo oscuro de las embocaduras cierra el decorado y no pretende ser el trazado completo. Sin calle, Catastro, vía ni colisiones de juego; úsese para encuadres interiores o desde el brocal donde no haga falta ver el barrio.

El pozo, su galería y sus luces representan la reapertura de época actual. No montar el pozo en la recreación c. 1900: para el plano de entonces, montar la capa de vía sobre el tramo histórico del túnel. El pozo se abre y comprueba por separado con `TetuanSardineroSetCapture.gd`, que no carga el mapa ni admite la presencia de la vía. Posiciones de cámara, luz y escala quedan versionadas en esa prueba para poder repetirlas.

## Vía de rodaje, no mapa actual

`fuentes_assets/santander_stories/tetuan/via_pombo.glb` y su ancla JSON. `game/scripts/filming/TetuanPeriodTrack.gd` expone `mount(stage)`, solo por llamada explícita del rodaje. Borrar la instancia o su escena quita la vía; no tiene collider ni se registra como zona en el mapa. La prueba de la capa utiliza la bóveda actual como banco de encuadre: no es una recreación histórica completa (faltan ocultar iluminación y galería modernas y vestir el exterior si salen en plano).

## Reproducción y pruebas

Desde una copia con el estado de origen `d9a30cb25ca7a4659be3d2d9f28c1a500c622365` en `--base`, y otra con ese mismo estado y el generador en `--root`:

```sh
python -m pipeline.tunnels.tetuan_identity --base /ruta/base-limpia --root .
python -m pipeline.tunnels.tetuan_shaft_set --root .
python pipeline/sync_game_assets.py
godot --headless --path game --editor --import
godot --headless --fixed-fps 120 --path game --script res://scripts/tests/FootBoreSmokeTest.gd
godot --headless --path game --script res://scripts/tests/TetuanSardineroSetCapture.gd
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/TetuanSardineroSetCapture.gd
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/TetuanIdentityCapture.gd -- actual
CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/TetuanIdentityCapture.gd -- epoca interior
```

La prueba comprueba entrada desde ambas bocas, 215/215 puntos caminados por sentido sin teletransporte, suelo y galería cubierta en su estado jugable, profundidad física de un refugio y pared contigua, recarga de zonas (ruta de F5) y activación/retirada explícita de la vía. Los cuatro rayos superiores coinciden con el control (dos de calzada, un apoyo del capuchón original y un punto de terreno). No certifica la bicicleta, la alineación histórica centimétrica ni los movimientos de un tranvía. No se modificó el túnel vehicular ni se publicó el mapa.
