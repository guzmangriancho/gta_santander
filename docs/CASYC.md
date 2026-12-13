# CASYC de Tantín

Se sustituye el exterior completo del antiguo Monte de Piedad, Calle Tantín 25. No hay interiores jugables ni entrada funcional. El CASYC ocupa la manzana al norte de Tantín, entre Sevilla, San Celedonio y Alonso Ercilla. OSM `802943186`, Catastro `4929201VP3142H` (partes 1 a 5), chunk `c_28_12`. El Paraninfo al sur de Tantín (`4929401VP3142H`) queda tal como estaba.

## Referencias y alcance

- [Ayuntamiento de Santander](https://www.santander.es/servicios-ciudadano/areas-tematicas/otros-espacios-culturales/sala-exposiciones-casyc) y [Turismo de Santander](https://turismo.santander.es/casyc): identificación y acceso desde Tantín.
- [Google Maps, satélite](https://www.google.com/maps/@43.464593,-3.805814,156m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) y PNOA Máxima Actualidad (IGN/SCNE, CC BY 4.0), recorte de 100 × 100 m con norte arriba, EPSG:25830 `434762,4812669,434862,4812769`: manzana, giro de la entrada, alas y cubiertas. Solo PNOA se reproduce en la comparación.
- Street View, agosto de 2026: chaflán suroeste de Tantín, esquina de Alonso Ercilla y anexo de Sevilla/San Celedonio. Portal de arco, peldaños de esquina, dos rótulos verticales, balaustradas, galería alta, rejillas de la fachada este y paño bajo del anexo.
- [Fundació LDM: Monte de Piedad de Santander](https://www.fldm.cat/es/monte-de-piedad-de-santander/): torre, triple arco, escudo y coronación. Las alturas sobre rasante, los relieves, las cubiertas, las banderas y la caja de instalaciones se interpretaron a partir de imágenes; no son medidas de obra. Se mantiene el terreno original, incluidas las franjas verdes simplificadas visibles junto a los muros, y no se añade una acera para taparlas.

## Construcción

`pipeline/landmarks/casyc.py` genera un exterior y una malla de colisión, ambos anclados en `(-377, -285)`. Genera también los dibujos originales de sillares, pizarra y rótulos incrustados en el GLB, sin píxeles de Google. La huella parte de la unión de las cinco partes y respeta la diferencia de altura entre el cuerpo principal, el anexo de CASYC Photo y la torre. Se comprueba por separado el chaflán de la puerta y los tres peldaños, dentro de la misma colocación.

Los cuatro lados y la cornisa usan la misma envolvente que la colisión. Solo salen del plano los elementos del edificio, incluidos balcones y escalera. Se quitan 205 triángulos de GTAB (86 del grupo 4, 86 del 9, 33 del 10), se excluyen cinco partes del generador de fachadas y se excluye esa referencia del oclusor original y del generador automático. Los 162 triángulos seleccionados del Paraninfo conservan exactamente sus índices y sus búferes de vértices; Godot conserva 26 caras fuente y la colisión de la cubierta del Paraninfo. No cambia ningún GTAR, GTAP, fichero de terreno, grafo de calles ni controlador.

## Verificación

- Proyección del GLB final contra GTAR: despeje visual mínimo de 1,272 m a la calzada y 2,072 m a las marcas; colisión a 1,362 m y 2,161 m, sin solapamiento. En el portal se comprobó el muro con un rayo de colisión (`casyc_edificio`, ID de F6/K) y se comprobó el peldaño intermedio a cota 24,310 m.
- `CasycSmokeTest.gd`: alta, F5 sin duplicados, salida y regreso del chunk, ocultación completa por F1, restauración y colisiones. Las cuatro aceras y el giro delante del portal se recorren en ambos sentidos. Se probaron también cuatro cruces en los dos sentidos con y sin colisión CASYC: en los ocho recorridos de cruce el personaje se queda corto en los mismos puntos de las transiciones originales; no se modificó el movimiento para ocultarlo.
- `CasycCapture.gd`: aérea, Tantín/Sevilla, Alonso Ercilla, anexo y detalle de portal. Antes y después con idénticas cámaras. Las cinco vistas con F1 coinciden píxel a píxel. En las primeras capturas se vio un hueco bajo la torre y dos cámaras dentro o detrás de edificios: se solapó la base de la torre con la cubierta y se recolocaron las cámaras en la vía, sin tocar los vecinos. Se revisaron las vistas corregidas y la comparativa a tamaño móvil.
