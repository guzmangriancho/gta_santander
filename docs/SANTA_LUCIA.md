# Iglesia de Santa Lucía

Zona `centro/santa_lucia`, chunk `c_29_12`. Sustituye la extrusión genérica del edificio catastral `5228001VP3152G` (los 120 triángulos de la parcela en el GTAB original) por un modelo GLB procedural. Se deja intacto Cañadío: la prueba verifica que sus 69 objetos siguen colocados.

La fachada principal mira al sur, hacia Daoiz y Velarde. El pórtico tiene cinco arcos frontales abiertos sobre cuatro columnas con capiteles jónicos, más un arco lateral en cada costado. Las tres puertas del fondo son hojas oscuras con cuarterones dorados y hay tres faroles colgantes. El cuerpo de la iglesia arranca detrás del pórtico real: el jugador puede entrar en los huecos de los arcos, por lo que el modelo no usa un plano cerrado como fachada. La escalinata tiene siete peldaños visuales de piedra sobre una rampa física continua (la misma solución que Cañadío), ajustada a las cotas reales del terreno del juego. La torre lleva tres relojes, vanos de campana con celosías y cúpula de cinc con cruz. La nave alta tiene cubierta de teja, el anexo oeste otra independiente y la cabecera un ábside curvo. Se simplifican estatuas, pináculos y tallas del frontón.

La parcela original abarcaba también el pórtico, así que el modelo ocupa esa huella completa. No se tocan terreno, calzadas, rutas, POIs ni fachadas automáticas vecinas. El ref catastral queda excluido de las fachadas auto y de los occluders, como el resto de landmarks.

## Referencias contrastadas

| Fuente | Aplicación y límites |
| --- | --- |
| Ortofoto PNOA del IGN, recorte 108 x 90 m norte-arriba ([enlace](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=435050,4812530,435158,4812620&WIDTH=1080&HEIGHT=900)) | Huella real, ábside, cubiertas y cúpula de la torre. Consultada 12 dic 2026. Obra derivada de PNOA Máxima Actualidad, IGN / SCNE, [CC BY 4.0](https://www.scne.es/productos_info.html). |
| Google Street View, julio de 2026, frente sur | Pórtico de cinco arcos, cuatro columnas, tres puertas, escalinata ancha, faroles colgantes, torre con relojes. Solo referencia visual. |
| Google Street View, agosto de 2025, lado de Cañadío | Arcadas laterales, ventanales y plinto. Solo referencia visual. |
| [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Iglesia_Santa_Luc%C3%ADa_(Santander,_Cantabria).jpg) | Torre con tres relojes, cúpula compacta azul-gris, molduras y arcos laterales. Solo referencia visual. |
| [Turismo de Cantabria](https://turismodecantabria.com/lugar-interes/iglesia-de-santa-lucia/) y [catálogo monumental de Santander](https://www.santander.es/sites/default/files/t18_a14_pg97_catalogo_monumentos.pdf) | Planta rectangular, nave única, pórtico monumental jónico, Zabaleta 1854-1868. |
| Catastro `5228001VP3152G` | Anclaje de la parcela a sustituir y alturas base del terreno. |

No se incorporan fotos de terceros al juego; las vistas de Google son solo referencia.

## Repetir la comprobación

```sh
PYTHONPATH=/tmp/cangeo python pipeline/landmarks/santa_lucia.py   # regenera GLB; --trim-native solo con un GTAB sin recortar
python pipeline/sync_game_assets.py
godot --headless --editor --path game --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SantaLuciaSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/SantaLuciaCapture.gd -- prueba
```

La prueba de humo carga el chunk real del mundo, confirma una única iglesia y los 69 objetos de Cañadío, comprueba cotas del suelo del pórtico y de la pendiente de la escalinata, y camina con el controlador de peatón subiendo, bajando y entrando por un segundo vano sin saltar. Después descarga y recarga el chunk.

## Corrección: muros invisibles desde el oeste

Las cajas cerradas del modelo usaban el winding horario interno de
`Mesh.box`, así que con culling trasero los muros oeste y norte se veían
transparentes desde fuera (la "geometría mala por su izquierda"). La malla
visual usa ahora normales exteriores explícitas por cara; la malla de
colisión conserva el winding original porque las pruebas de juego se
verificaron con ella y Godot trata las caras cóncavas como de un solo lado.
El smoke test exige subir y bajar la escalinata sin saltar.
