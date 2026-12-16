# Bordes de acera ajustados a la celda de 5 m

La pasada de bloques rellenaba celdas enteras de terreno (5 m), y en taludes o jardines el borde quedaba como escalera de ángulos rectos en vez de seguir la línea real. En el muelle de Maura la acera generada además quedó unos centímetros sobre el solado original continuo, mostrando dientes de sierra sobre la plataforma de la Grúa de Piedra.

`pipeline/pilots/sidewalk_grid_scan.py` localiza tramos monótonos de esa escalera: vértices en la rejilla exacta de 5 m, al menos cuatro peldaños en ambos ejes y cuerda recta de 14 a 60 m contenida en la piedra existente. `pipeline/pilots/straighten_sidewalk_edges.py` recorta solo caras genéricas a ras y reconstruye un faldón recto asentado en el terreno. No toca calzadas, marcas, ciclovía roja ni blanca, terreno, grafo peatonal ni objetos. Rechaza el tramo si cruza calzada, otro acabado, acceso peatonal o edificio, un límite protegido (`config/pavement_preserved_edges.json`, incluido el contorno de colisión del MUPAC), un final de calle documentado, la costa o terreno húmedo, o si desconectara superficie.

En el muelle de Maura se retira la capa superior duplicada dentro de la huella exacta del solado nativo (`muelle_calderon.authored_park`, y=4,14), conservando la ciclovía roja y el remate blanco.

Resultado: 182 candidatos en 51 teselas; 135 rectificados en 46 teselas (2.326 m de cuerda) más 391,75 m² de solape retirado en Maura; 47 tramos conservados por cruzar accesos o límites protegidos. Validación: 786 rayos antes/después sin fallos (el punto del MUPAC quedó protegido tras detectarlo la primera pasada), pruebas nativas Grúa de Piedra, Muelle de Calderón y Pereda, y comparación byte a byte de los grupos de calzadas y marcas en las 47 teselas.
