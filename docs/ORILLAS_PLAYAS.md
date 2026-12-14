# Orillas: Bañaperros, Rosamunda y Somo

La línea de agua seguía los escalones de la malla de 5 m. Se suaviza el contorno a cota 0 y se traslada el resultado a una franja estrecha de la malla y de su colisión. El cambio se desvanece antes de llegar a la playa alta y al fondo. En Rosamunda se conserva el núcleo de la lengua rocosa. No se modifican materiales, espuma, fotos, caminos ni la vista lejana de 50 m. La cara oeste de Bañaperros no es parte de este cambio.

En los tres tramos baja el giro medio del borde, medido sobre la interpolación triangular del juego, y no aparecen islas ni charcos nuevos. En la malla de 5 m, el desplazamiento de la orilla no pasa de 4,1 m en los tramos medidos. En el nivel intermedio de 10 m la mejora también es medible, pero su mayor desplazamiento local es de 6,9 m en Somo. La referencia de la forma es la geometría del juego, no una cartografía nueva de la línea de marea.

| Tramo | Giro medio, 5 m | Desplazamiento de orilla p95/máx., 5 m |
| --- | ---: | ---: |
| Bañaperros, flanco este | 4,17° → 0,67° | 2,58 / 3,55 m |
| Rosamunda | 3,51° → 1,29° | 2,78 / 4,09 m |
| Somo | 4,30° → 0,38° | 1,36 / 2,42 m |

## Reproducir

Desde el padre de este cambio, con el script y sus dependencias de Python disponibles, `python3 pipeline/pilots/playas_orillas.py --apply` mide y escribe las cinco celdas. Sin `--apply` solo comprueba el resultado; con `--plot-dir` genera también mapas de diagnóstico. La base de datos del terreno integrado es la revisión `0d54a14d`; indicar `--base 0d54a14d` para reproducir estas medidas sobre ella.

Para comprobar imagen y colisión, ejecutar `CAPTURE_DIR=/ruta/existente godot --path game --rendering-method gl_compatibility --fixed-fps 60 --script res://scripts/tests/ShorelineCapture.gd -- banaperros`. También acepta `rosamunda`, `somo` y `sardinero` (control). Las tomas cenitales tienen cámara fija. A pie se usa la misma pose de cámara relativa al peatón, que apoya los pies en el suelo de cada versión. En modo headless se ejecuta el paseo sin guardar imágenes.
