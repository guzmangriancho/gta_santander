# Barandilla de El Camello

Assets para juego, basados en el tramo de la avenida de la Magdalena que aparece en Google Street View en abril de 2023. Dos travesaños redondos de color cobalto, postes de piedra clara con dos aros azules y remate redondeado, y montantes con cuatro rizos. Sin banco, farola ni vallas de obra.

## Montaje

- GLB con materiales PBR planos; OBJ y `materiales.mtl` como alternativa. Formatos sin texturas externas.
- Unidades en metros. Eje local X a lo largo del paseo, Y hacia arriba. El origen del poste está al pie y sobre su eje. El origen del vano está sobre el eje del primer poste, a nivel del pavimento.
- `vano_doble`: 6,72 m entre ejes, para el tramo largo de la captura. Coloca postes en X = 0 y 6,72; para continuar, el poste del enlace se comparte.
- `vano_simple`: 4,48 m entre ejes, variante corta para ajustar el trazado, inspirada en los tramos cortos de la vista general. No es una medida de campo.
- `pretil_opcional`: zócalo de 6,72 m; su cara superior toca el pie del montante. Escálalo en X a 2/3 para el vano simple, o usa el propio borde del paseo del juego.
- `ejemplo_dos_vanos`: dos vanos dobles, tres postes y dos piezas de pretil. Importa el ejemplo para ver las uniones, o monta tus propios tramos a partir de las piezas sueltas. Para una curva real, ajusta cada tramo al trazado: los vanos de este lote son rectos.

Altura nominal del poste: 1,26 m. Todas las medidas son proporciones de trabajo estimadas para el juego, no planos de obra. Los GLB se han leído, comprobado y renderizado; no se han importado en el juego.

## Triángulos

- `poste`: 1416
- `vano_doble`: 1952
- `vano_simple`: 1008
- `pretil_opcional`: 20
- `ejemplo_dos_vanos`: 8192

## Referencias

- abril_2023_detalle: https://www.google.com/maps/place/Playa+del+Camello/@43.47042,-3.7769793,9a,30y,61.06h,71.35t/data=!3m7!1e1!3m5!1sHqYTt5zMD_l89YKO7kCUtA!2e0!6shttps:%2F%2Fstreetviewpixels-pa.clients6.google.com%2Fv1%2Fthumbnail%3Fcb_client%3Dmaps_sv.tactile%26w%3D900%26h%3D600%26pitch%3D18.64950741875917%26panoid%3DHqYTt5zMD_l89YKO7kCUtA%26yaw%3D61.05602577532458!7i16384!8i8192!4m6!3m5!1s0xd494b057dd42a3d:0x6368d34f4848db8e!8m2!3d43.4694795!4d-3.7757884!16s%2Fg%2F120_4jnt?entry=ttu&g_ep=EgoyMDI2MTIwOC4wIKXMDSoASAFQAw%3D%3D
- abril_2023_tramos: https://www.google.com/maps/place/Playa+del+Camello/@43.4703404,-3.7769123,9a,75y,25.09h,62.03t/data=!3m7!1e1!3m5!1shWSES3DPB22pCkyx3JPXXg!2e0!6shttps:%2F%2Fstreetviewpixels-pa.clients6.google.com%2Fv1%2Fthumbnail%3Fcb_client%3Dmaps_sv.tactile%26w%3D900%26h%3D600%26pitch%3D27.968509223607043%26panoid%3DhWSES3DPB22pCkyx3JPXXg%26yaw%3D25.088538006334087!7i16384!8i8192!4m6!3m5!1s0xd494b057dd42a3d:0x6368d34f4848db8e!8m2!3d43.4694795!4d-3.7757884!16s%2Fg%2F120_4jnt?entry=ttu&g_ep=EgoyMDI2MTIwOC4wIKXMDSoASAFQAw%3D%3D
- mayo_2022_detalle: https://www.google.com/maps/place/Playa+del+Camello/@43.4704821,-3.7770117,9a,37.5y,40.29h,62.78t/data=!3m8!1e1!3m6!1sQpsW3vHj3zO8rNeu8hI73A!2e0!5s20220501T000000!6shttps:%2F%2Fstreetviewpixels-pa.clients6.google.com%2Fv1%2Fthumbnail%3Fcb_client%3Dmaps_sv.tactile%26w%3D900%26h%3D600%26pitch%3D27.219419115560612%26panoid%3DQpsW3vHj3zO8rNeu8hI73A%26yaw%3D40.292107220063606!7i16384!8i8192!4m7!3m6!1s0xd494b057dd42a3d:0x6368d34f4848db8e!8m2!3d43.4694795!4d-3.7757884!10e5!16s%2Fg%2F120_4jnt?entry=ttu&g_ep=EgoyMDI2MTIwOC4wIKXMDSoASAFQAw%3D%3D
- contexto_reformas: https://grupoalceda.com/sustitucion-barandillas-el-sardinero/
