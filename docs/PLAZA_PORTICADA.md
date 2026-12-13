# Plaza Porticada: revisión de las arcadas y accesos

La banda central añadida quedaba a la cota máxima de todo el eje, no a la de cada tramo. Se retiró: quedan visibles la calzada, los bordes y el suelo originales, sin nuevos planos de calzada o colisión. La textura con ventanas se sustituyó por sillar liso en arcos y pilares; los dos cuerpos ya recreados tienen vanos superiores de proporción fija en vez de ventanas estiradas por UV. Los otros bloques originales no reciben fachadas superpuestas. Es una aproximación: el detalle y las cubiertas del conjunto no reproducen todas las crujías reales.

Se abren pasos en el eje existente hacia Juan de Herrera y Plaza del Príncipe. En el este se recortan solo los 28 triángulos de los testeros del paso (parcela `4827314VP3142F`), preservando el techo y los laterales. La colisión no cambia el suelo. Se comprueban suelo original, altura libre y fábrica sobre los dos pasos, y el acceso a la Muralla permanece independiente.

Referencias: ortofoto PNOA 80 × 80 m, EPSG:25830 `434733,4812423,434813,4812503`, IGN/SCNE CC BY 4.0; satélite de Google Maps y Street View de Juan de Herrera 26, agosto de 2025 (`2TMrguYD93GeMvuoNj_9QA`, solo como referencia).

Regenerar con `python pipeline/landmarks/plaza_porticada.py`; `--trim-east-portal` se aplica al GTAB original y comprueba cuántos triángulos retira. Validar con `CentroSmokeTest.gd -- porticada muralla` y `PorticadaCapture.gd`.

`PorticadaTraversalTest.gd` recorre los dos pasos con el controlador del jugador en ambas direcciones. F1 oculta y recupera la arquitectura de la zona.

## Galería porticada

Los muros de planta baja de los dos cerramientos propios quedan retranqueados 3 m tras el plano de los arcos, con techo de galería y escaparates: la planta baja es una galería continua como en la plaza real. Las plantas altas mantienen su línea y huecos. Los dos pasos principales no cambian y los recorridos peatonales siguen pasando. Quedan pendientes los volúmenes genéricos del perímetro este y sur, que no forman parte de los cerramientos propios.
