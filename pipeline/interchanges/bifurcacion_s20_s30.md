# Bifurcación S-20 / S-30 · Segundo enlace de prueba

Un ensayo local en la aproximación junto al Parque Científico y Tecnológico de Cantabria. Se inspeccionaron el [PNOA](https://www.ign.es/wms-inspire/pnoa-ma), el grafo de carreteras y el de carriles de la isla, y las mallas cargadas en Godot. La lámina usa un recorte de referencia de 240 m y las mismas cámaras antes y después. Los tres recortes PNOA y sus peticiones originales se incluyen en el paquete. La [norma de señalización vertical](https://www.boe.es/buscar/doc.php?id=BOE-A-2014-3654) es una referencia de lenguaje visual, no una certificación de medidas.

**Reutilizable.** Borde blanco sobre firme comprobado, solo donde termina la calzada; si otra rama pavimentada sigue al otro lado no se traza un borde entre ambas. Bionda visual solo con hueco de mediana y terreno de la cota correcta. Pórtico con identificadores que existen en el grafo y flechas verificadas a la izquierda y derecha relativas al movimiento, sin carteles a destinos fuera del mapa. Los cuatro enlaces posibles desde los carriles a cada rama se comprueban en el grafo; los paneles orientan las ramas, no imponen un giro por carril.

**Específico.** Las dos ramas son autovías y comparten una plataforma durante parte del tramo. En la ortofoto hay cambios de carril y un cebreado que no coinciden con las huellas lógicas de la malla. No se trasladó el arcén, cuña, número de salida ni cebreado de El Alisal. Se conserva la separación interior original, incluso donde aparecen líneas próximas. El pórtico es nuevo, de aviso a las dos ramas (S-20 a la izquierda y S-30 a la derecha), no una copia de un panel real ni un nuevo mapa de destinos.

Se añadieron aproximadamente 2.105 m de líneas en total, sumando todos los bordes de ambas calzadas y ramas, no 2,1 km de corredor; y 376 m de bionda visual. Todo firme, acera y colisión de base es byte a byte idéntico en los tres chunks. Se verificaron 74.760 puntos de pintura. Los mismos cuatro recorridos de Godot se ejecutaron antes y después (cada rama y los dos carriles de vuelta), con 56 sondeos de firme y 76 comprobaciones en total. El registro de conducción y comprobaciones coincide entre ambos. No hay prueba manual, cambios de tráfico o aplicación al mapa principal.

## Reproducir

El código se ejecuta desde el repositorio con el commit del paquete y Python 3.10, NumPy 2.2.6, SciPy 1.15.3, Shapely 2.1.2, Pillow 12.3.0 y DejaVu Sans Bold de sistema. Usar el paquete extraído en `B` y una carpeta distinta en `OUT`:

```sh
python -m pipeline.interchanges.bifurcacion --base "$B/base" --output "$OUT"
(cd "$B" && sha256sum -c SHA256SUMS)
```

`base/` y `preview/` contienen solo los archivos que necesita el generador o sustituye la prueba. No son mapas jugables por sí solos. Para ver el resultado, usar una copia del juego con los hashes base originales y sustituir únicamente los tres GTAR de `preview/`, guardando copia. Para volver a ejecutar los recorridos puede usarse `bifurcacion-drive.json` con el script `InterchangeDriveTest.gd` existente en una copia del juego. El arcén de El Alisal–Corbán y los carteles de la isla quedan en sus ramas de referencia.
