# Pavimento urbano del mapa jugable

`pipeline/pilots/suelo_urbano_mapa.py` recorre el índice jugable completo. Usa las manzanas densas que cierran las calles de OpenStreetMap y confirman las huellas de Catastro, los bordes y anchuras de las calzadas de la malla del juego, y el color de la ortofoto PNOA para separar los frentes duros de zonas verdes. En parcelas abiertas necesita indicios próximos tanto a edificios como a calles. No presupone que todo lo que queda entre edificios es una plaza. Mantiene el asfalto separado de las baldosas, las superficies diseñadas anteriormente y las protecciones de parques, huertos, playas, aeródromo y jardines. No se modifican las alturas, las mallas físicas o las colisiones en esta pasada.

La plaza de los Condes es una excepción revisada en Mortera: el suelo cercano conserva la malla y los parterres; ambas distancias de terreno muestrean la huella exacta de la plaza, y las calzadas y aceras próximas siguen las caras terminadas de la malla vial. Los extremos de ese suplemento se funden con el pavimento general. Los tres niveles usan la misma baldosa que la acera del juego, con el mismo tinte, escala y repetición en coordenadas del mundo. Esto corrige el cambio de material; no modifica los bordillos nativos. La prueba de subida automática de dos bordillos de Mortera daba los mismos dos fallos, a −7,46 y +7,36 m, en la base anterior y en este cambio.

## Alcance y límites

- 429 celdas jugables consultadas, 321 con huellas o plazas para evaluar, 257 con superficie peatonal propuesta y 108 sin ese tipo de evidencia en el entorno consultado. Una celda puede contener agua o campo; no es un recuento de barrios ni de aceras individuales.
- Aproximadamente 9,75 km² de máscara peatonal por encima de 0,5 fuera de las máscaras de referencia, que ya incluyen el ajuste de los dos núcleos de Piélagos. Se mide sobre la máscara, no sobre la superficie final visible a ras de suelo: este número incluye superficies bajo edificios y la altura efectiva también limita el shader. No se suman las calzadas en esta cifra. Una franja sin evidencia queda como estaba; las sombras, pequeñas isletas, jardines privados y caminos sin trazar no se clasifican con precisión catastral.
- 268 páginas con datos (incluidos halo y asfalto). Fracciones de 125 m con halo de 6 m, 166 capas RG8 de 548² (aprox. 95 MiB para la matriz de texturas antes de otros costes). Ambos niveles de terreno comparten una sola matriz.

## Reproducción y controles

Con los insumos de `datos_reales/manifest.json`, el mundo compilado, Python, Pillow, NumPy, SciPy, Rasterio, Affine y Shapely 2, ejecutar `python pipeline/pilots/suelo_urbano_mapa.py /tmp/pavimento-mapa`. Las salidas `*-packed.png` contienen R = baldosa, G = asfalto y B sin usar; copiar exclusivamente esas páginas como `game/pilot_coastal_materials/pavimento-mapa/XX_ZZ.png`, descartando páginas obsoletas antes de importar en Godot. `report.json` registra la cobertura y `*-overlay.png` son controles, no materiales del juego.

En Barrio Monte-Somo junto a El Mazuco, el generador repone solo la banda de pavimento junto al bordillo que se ve en la [ortofoto PNOA de agosto de 2023](https://www.ign.es/wms-inspire/pnoa-ma). La regla se aplica al regenerar la página 40_09 y su solapa con la 40_10; no modifica el asfalto ni las mallas. El terreno es una capa base sencilla: las siluetas de vegetación de la ortofoto (como el seto de esa parcela) no recortan el material del suelo; los setos y copas van como objetos por encima. Recorte de referencia: `OI.OrthoimageCoverage`, EPSG:25830, BBOX `440670,4811472,440749,4811544`, 790 × 720 px; SHA-256 `d1d40879e6fe0e42c8519992be692b7b984d7b988eb668f76996064da8467b8e`.

La inspección con Godot compara tejido urbano de Santander, su borde norte, el entorno de Bezana y los pilotos en Liencres y Mortera, además del control costero en Somo. Comprobadas 1.535 solapas de lado o esquina (530 con cobertura), sin diferencias en los dos canales ni píxeles de halo fuera del mapa jugable. `PavimentoMapaSmokeTest.gd` se ejecuta con render gráfico para leer la matriz de Godot. `PavimentoPielagosSmokeTest.gd`, `PeredaSmokeTest.gd` y `CostaProceduralSmokeTest.gd` prueban las máscaras revisadas, el cruce en Pereda y la costa de forma independiente.

## Datos

Obra derivada de PNOA Máxima Actualidad, IGN / SCNE, y del MDT05. Huellas de la Dirección General del Catastro. Calles y zonas de OpenStreetMap © [colaboradores](https://www.openstreetmap.org/copyright), ODbL. Las fuentes, licencias y peticiones exactas están en `datos_reales/manifest.json`.
