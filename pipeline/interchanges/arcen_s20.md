# Arcén físico y cebreado · S-20, salida 2 desde Santander

Ensayo separado de los carteles de la isla. Un solo ramal en El Alisal–Corbán. El generador añade hasta 1,67 m de firme en el lado exterior, en un tramo de 103 m con transiciones de 10 m en los extremos. Añade 155,71 m² de firme para arcén y 6,09 m² entre las ramas. Mantiene todo el firme antiguo, el terreno, los grafos, los pórticos y el controlador. La pintura nueva muestra el borde del carril junto al arcén y tres chevrones. Recorta solo dos líneas blancas antiguas que se cruzaban en la punta. No reconstruye el resto de la plataforma.

El PNOA (petición WMS original junto a la imagen) y las fotos de la salida confirman el arcén y muestran un cebreado bastante más largo. La separación de carriles del juego no coincide por completo con el firme real. No se trasladó el dibujo 1:1: se mantuvieron los carriles originales y se añadió firme donde faltaba para apoyar la parte que sí cabía. Las medidas aquí son de la malla del juego, no un levantamiento de la carretera.

La malla añade triángulos al grupo de asfalto mayor del GTAR, el mismo que usa Godot para la colisión de carretera. El borde nuevo se recorta contra el firme existente; no duplica la superficie de los carriles. En las muestras geométricas la diferencia en la unión no supera 5,2 mm, la superficie nueva queda entre 25 y 152 mm sobre el terreno y se verifican 1.876 puntos de pintura. Los 14.810 triángulos originales de asfalto mayor conservan las mismas coordenadas, orden y atributos; asfalto secundario y aceras no cambian. Se volvieron a ejecutar las diez rutas automáticas del enlace, cuatro comprobaciones de gálibo del puente, 16 de superficie auxiliar y 68 comprobaciones de colisión del firme nuevo (33 en el arcén, 35 en el cebreado). También pasaron 36 pruebas Python. No es conducción manual ni una prueba de tráfico.

## Reproducir

Desde el repositorio, usando Python 3.10, NumPy 2.2.6 y Shapely 2.1.2, con la ruta absoluta al paquete en `B` y una carpeta de salida distinta en `OUT`:

```sh
python -m pipeline.interchanges.arcen --base "$B/base" --painted "$B/base" --output "$OUT"
(cd "$B" && sha256sum -c SHA256SUMS)
```

`base/` contiene únicamente el grafo local, el terreno y la malla exacta de antes del ensayo. El generador valida sus sumas y no escribe sobre ellos. `preview/` contiene la malla de comparación, no una instalación del juego. Para abrirla, usar una copia que ya tenga los carteles del commit de referencia; verificar primero que el GTAR original de `c_19_11` coincide con el de `base/`. Sustituir solo ese GTAR en la copia de prueba. No es un cambio en el juego principal. El JSON de pruebas del motor se ejecuta opcionalmente en la copia desde `interchange_tests/s20_alisal_uso_arcen.json`, con el `InterchangeDriveTest.gd` que ya trae el juego. Las cámaras exactas de la comparación están en `evidencia/arcen.cams`.

Fuentes: [IGN/CNIG PNOA](https://www.ign.es/wms-inspire/pnoa-ma), [Norma de marcas viales](https://www.boe.es/buscar/doc.php?id=BOE-A-1987-22091) como referencia de función y [Ayuntamiento de Santander](https://www.santander.es/sites/default/files/5_transporte.pdf) como referencia del enlace. `carteles-referencia.md` conserva las fotos de la segunda pasada; se respeta la versión posterior de los carteles con destinos de la isla.
