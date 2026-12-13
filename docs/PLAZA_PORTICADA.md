# Plaza Porticada: revisión de las arcadas y accesos

La banda central añadida quedaba a la cota máxima de todo el eje, no a la de cada tramo. Se retiró: quedan visibles la calzada, los bordes y el suelo originales, sin nuevos planos de calzada o colisión. La textura con ventanas se sustituyó por sillar liso en arcos y pilares; los dos cuerpos ya recreados tienen vanos superiores de proporción fija en vez de ventanas estiradas por UV. No se añaden fachadas superpuestas. Es una aproximación: el detalle y las cubiertas del conjunto no reproducen todas las crujías reales.

Se abren pasos en el eje existente hacia Juan de Herrera y Plaza del Príncipe. En el este se recortan solo los 28 triángulos de los testeros del paso (parcela `4827314VP3142F`), preservando el techo y los laterales. La colisión no cambia el suelo. Se comprueban suelo original, altura libre y fábrica sobre los dos pasos, y el acceso a la Muralla permanece independiente.

Referencias: ortofoto PNOA 80 × 80 m, EPSG:25830 `434733,4812423,434813,4812503`, IGN/SCNE CC BY 4.0; satélite de Google Maps y Street View de Juan de Herrera 26, agosto de 2025 (`2TMrguYD93GeMvuoNj_9QA`, solo como referencia).

Regenerar con `python pipeline/landmarks/plaza_porticada.py`; `--trim-east-portal` se aplica al GTAB original y comprueba cuántos triángulos retira. Validar con `CentroSmokeTest.gd -- porticada muralla` y `PorticadaCapture.gd`.

`PorticadaTraversalTest.gd` recorre los dos pasos con el controlador del jugador en ambas direcciones. F1 oculta y recupera la arquitectura de la zona.

## Galería y perímetro: revisión en pruebas

Se reconstruyen cinco edificios del conjunto de posguerra y la parcela del flanco derecho a partir de las huellas de todas sus partes: `4827309VP3142F`, `4827314VP3142F`, `4827315VP3142F`, `4827317VP3142F`, `4827325VP3142F` y `4827308VP3142F`. Los volúmenes y las colisiones propias sustituyen a la geometría nativa atribuible a esas parcelas, y se excluyen sus fachadas automáticas. La parcela `4827308VP3142F` conserva las huellas y alturas de sus siete volúmenes. Se rehace en piedra el frente a la plaza y se retranquea el muro de planta baja: los tres arcos pequeños a la derecha del paso de Juan de Herrera abren a la galería y terminan ante un fondo con vanos, sin salida nueva. La forma y el detalle de las cubiertas son aproximados. No se añaden suelos, carreteras, marcas ni capas de fachada.

Para aplicar el recorte a la malla del estado inmediatamente anterior a esta revisión, ejecutar `python pipeline/landmarks/plaza_porticada.py --trim-replaced-buildings`. Esa operación elimina 2864 triángulos de edificios desde la versión publicada anterior a los recortes del perímetro, o 275 si ya se aplicó la primera revisión de cinco parcelas. Repetirla sobre el resultado no elimina más. Los triángulos atribuibles también a una parcela no reemplazada se conservan. Para regenerar solo los modelos, omitir el argumento.

En pruebas con el controlador del jugador funcionan los accesos de Juan de Herrera y Plaza del Príncipe, un arco pequeño junto al paso principal y unos 20 m de recorrido longitudinal por la galería oeste, todos en ambas direcciones. En otro arco oeste (z = -10,6 m) se entra desde la plaza, pero al volver desde la galería el borde de la superficie peatonal nativa bloquea el paso. No se considera verificada toda la galería. El terreno nativo queda visible bajo las arcadas y las cubiertas siguen simplificadas.
