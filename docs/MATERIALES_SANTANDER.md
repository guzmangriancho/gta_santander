# Materiales de Santander

## Referencias y decisiones

Las imágenes sirven para decidir escala, juntas, familias y paleta. Ninguna se ha convertido en textura del juego.

- [Calle del Sol 37, Street View](https://www.google.com/maps/place/C.+del+Sol,+Santander,+Cantabria,+Spain/@43.4652703,-3.7991748,29a,75y,272.7h,90t/data=!3m7!1e1!3m5!1sDgPPMGoBgeMz8-qss7vAUQ!2e0!6shttps:%2F%2Fstreetviewpixels-pa.clients6.google.com%2Fv1%2Fthumbnail%3Fcb_client%3Dmaps_sv.tactile%26w%3D900%26h%3D600%26pitch%3D0%26panoid%3DDgPPMGoBgeMz8-qss7vAUQ%26yaw%3D272.7034353890121!7i16384!8i8192!4m6!3m5!1s0xd494bb1732e8829:0x3336471032f13ed9!8m2!3d43.4652544!4d-3.7997651!16s%2Fg%2F11bwf38hbt?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) (julio de 2026): ladrillo apagado, recercados y esquinas claras, revocos en tonos distintos en la misma calle. No trasladar los ornamentos de un hito a todos los bloques.
- [Calle Castelar, Street View](https://www.google.com/maps/place/C.+Castelar,+39004+Santander,+Cantabria,+Spain/@43.4628416,-3.7934498,6a,75y,1.66h,90t/data=!3m7!1e1!3m5!1saI8mYk0Zn0hoWmRwdb2g_A!2e0!6shttps:%2F%2Fstreetviewpixels-pa.clients6.google.com%2Fv1%2Fthumbnail%3Fcb_client%3Dmaps_sv.tactile%26w%3D900%26h%3D600%26pitch%3D0%26panoid%3DaI8mYk0Zn0hoWmRwdb2g_A%26yaw%3D1.6594646393721464!7i16384!8i8192!4m6!3m5!1s0xd494badc091995b:0x7c6a75be870b7644!8m2!3d43.4628801!4d-3.7928357!16s%2Fg%2F11c5x8584n?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) (agosto de 2026): frentes de piedra clara, galerías acristaladas claras y perfiles modernos oscuros. Inspira la alternancia de sillería, ladrillo y revoco, no las proporciones exactas de los edificios.
- [Tejados santanderinos, El Tomavistas](https://eltomavistasdesantander.com/2014/03/16/tejados-santanderinos/): la foto muestra principalmente teja rojiza y también cubiertas oscuras y planas. Sirve para graduar las tejas, no para inferir el material de cada cubierta.
- [Rehabilitación del Paseo Pereda 35, Pablo Lastra](https://pablolastra.es/proyecto/rehabilitacion-cubiertas-fachadas-edificio-pereda-35-santander/): documenta mansarda de pizarra, piedra en fachada, galerías de madera y balcones metálicos. La pizarra inclinada es un acabado plausible, no una identificación catastral.
- [Turismo Santander, Río de la Pila y Paseo Pereda](https://turismo.santander.es/que-hacer/paseos-por-santander/miradores-e-instagramers): referencia para comprobar cubiertas en contexto, desde cotas altas.

Las altas de `texturas_santander.json` usan familias de fachada y cubierta separadas. Las texturas de fachada se asignan a los grupos de muro de la malla, que se eligen por edificio, altura, uso y año cuando existe; no añaden una capa encima. Se conservan los presets de ventanas y ornamentos para no rediseñar fachadas por cambiar su textura. Los hitos y las reglas manuales conservan prioridad. Las cubiertas de teja y las oscuras tienen albedo, normal y patrón distintos; no se inventa pendiente ni se modifica la forma existente. La cubierta oscura plana mantiene un acabado mate, sin simular tejas.

| Grupo de la malla | Acabado | Dónde entra en la selección existente |
| --- | --- | --- |
| 0 | `tex_revoco_arena`, revoco fino | Diversos edificios residenciales; aparece también en perfiles cívicos e históricos y en edificios altos o recientes. |
| 4 | `tex_silleria_crema`, sillería clara | Uno de los acabados con mayor peso en construcciones antiguas o cívicas; también puede aparecer en vivienda y comercio. |
| 7 | `tex_ladrillo_apagado`, ladrillo mate | Una de las opciones de vivienda urbana de mediados y finales del siglo XX y de bloques más altos/recientes. |
| 10 | `tex_teja_atlantica`, teja cerámica | Principalmente vivienda de altura baja o media. |
| 11 | `tex_pizarra_grafito`, cubierta oscura | Bloques altos, oficinas y usos industriales según la malla. Mate en paños planos; juntas de pizarra solo donde la malla ya tiene pendiente. |

Los grupos son elecciones deterministas del pipeline, no una identificación del material real de cada edificio. Las mallas antiguas pueden usar una selección simplificada. Los edificios demuestran acabados seleccionados de forma automática, no asignaciones hechas para la captura.

Las calzadas y aceras reciben acabados en los propios triángulos de tablero GTAR, sin cubrir marcas, bordillos ni pistas de tierra. El Camello usa el ID peatonal estable y el corredor documentado para localizar la plataforma GTAP: la malla cocida aún no etiqueta cada triángulo con su ID OSM. No se amplía el corredor si desaparece el ID al regenerar. Se conserva la malla original para colisiones y para volver al acabado base al desactivar la zona.

El verde de los parques, jardines y zonas de juego GTAP marca un tipo de superficie; no es el acabado final. `urban_boolean.py` reserva el RGB `(.35, .65, .37)` para el tablero y `(.25, .47, .27)` para los cantos. Conserva el mismo código en los tres vértices de cada triángulo. El material GTAP usa la textura nativa de césped, en coordenadas del mundo y con la misma escala y pérdida gradual de detalle que el terreno. La piedra y los demás códigos conservan su acabado. Los tratamientos locales de Pereda y El Camello mantienen prioridad. No reutilices esta clasificación en GTAR: el color de una isleta no basta para identificar una zona ajardinada.

## Fuente de cada imagen

- PNG generales en `assets/biblioteca/comun/texturas`; PNG específicos en `assets/biblioteca/local/<zona>/<sitio>/texturas`. Usa el índice maestro y los registros de escala para los materiales del juego. Los exportadores de hitos leen desde `pipeline/materiales/canon.py`.
- Las Llamas: `tarima_llamas_albedo.png` es el origen; el GLB visual lo empaca. El GLB de colisión ya no lleva imagen. No edites los GLB para cambiar la tarima: ejecuta `python pipeline/landmarks/llamas_parque.py`.
- Pereda/Botín: `texturas/<modelo>/` conserva los 16 PNG que antes solo estaban accesibles dentro de tres GLB. Los archivos coinciden byte a byte con lo visible; las colisiones no tienen imágenes. Excepción heredada: la malla y el material de los GLB son la única exportación conservada, sin un generador de geometría versionado. `reempacar_glb.py` permite actualizar el PNG en ese GLB sin reexportar la geometría ni inventar un archivo fuente. Conserva la geometría y el ajuste UV existente como referencia.
- La pizarra y la piedra de varios hitos, y la teja y el sillar de Mortera, se empaquetan desde una sola copia de cada PNG. El manifiesto conserva el mapa de imágenes exportadas. Las imágenes incrustadas de hitos no incluidos en el manifiesto se conservan como legado; el inventario permite identificarlas antes de decidir si merece la pena migrarlas.

## Comprobaciones

```sh
python pipeline/materiales/reempacar_glb.py            # previsualiza; --aplicar escribe
python pipeline/materiales/verificar_glb.py --inventario
python pipeline/sync_game_assets.py
godot --headless --path game --editor --import
godot --headless --path game --script res://scripts/tests/NativeParkTurfSmokeTest.gd
godot --headless --path game --script res://scripts/tests/CamelloSurfaceSmokeTest.gd
godot --headless --path game --script res://scripts/tests/AutoFacadeSmokeTest.gd
```

Si cambias una textura procedural, regenera con `python pipeline/materiales/generar_fachadas.py` o `python pipeline/materiales/generar_asfalto.py`, según el origen. Revisa en el juego con las mismas cámaras desde la calle y desde el aire. `WorldMaterialCapture.gd` tiene cámaras de El Camello y del centro para repetir estas comparativas.

Para comprobar el césped GTAP, `NativeParkTurfCapture.gd` compara ambos estados con cámara y luz fijas. En un entorno con ventana, ejecuta `CAPTURE_DIR=/ruta/capturas godot --path game --rendering-method forward_plus --script res://scripts/tests/NativeParkTurfCapture.gd -- gtap`. Añade `camello` después del prefijo para el otro encuadre. La opción `isolated` carga solo la malla GTAP de prueba; no verifica una escena completa.
