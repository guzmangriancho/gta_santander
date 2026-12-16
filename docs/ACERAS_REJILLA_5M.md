# Bordes de acera ajustados a la celda de 5 m

La pasada de bloques rellenaba celdas enteras de terreno (5 m), y en taludes o jardines el borde quedaba como escalera de ángulos rectos en vez de seguir la línea real. En el muelle de Maura la acera generada además quedó unos centímetros sobre el solado original continuo, mostrando dientes de sierra sobre la plataforma de la Grúa de Piedra.

`pipeline/pilots/sidewalk_grid_scan.py` localiza tramos monótonos de esa escalera: vértices en la rejilla exacta de 5 m, al menos cuatro peldaños en ambos ejes y cuerda recta de 14 a 60 m contenida en la piedra existente. `pipeline/pilots/straighten_sidewalk_edges.py` recorta solo caras genéricas a ras y reconstruye un faldón recto asentado en el terreno. No toca calzadas, marcas, ciclovía roja ni blanca, terreno, grafo peatonal ni objetos. Rechaza el tramo si cruza calzada, otro acabado, acceso peatonal o edificio, un límite protegido (`config/pavement_preserved_edges.json`, incluido el contorno de colisión del MUPAC), un final de calle documentado, la costa o terreno húmedo, o si desconectara superficie.

En el muelle de Maura se retira la capa superior duplicada dentro de la huella exacta del solado nativo (`muelle_calderon.authored_park`, y=4,14), conservando la ciclovía roja y el remate blanco.

Resultado: 182 candidatos en 51 teselas; 135 rectificados en 46 teselas (2.326 m de cuerda) más 391,75 m² de solape retirado en Maura; 47 tramos conservados por cruzar accesos o límites protegidos. Validación: 786 rayos antes/después sin fallos (el punto del MUPAC quedó protegido tras detectarlo la primera pasada), pruebas nativas Grúa de Piedra, Muelle de Calderón y Pereda, y comparación byte a byte de los grupos de calzadas y marcas en las 47 teselas.

## Segunda pasada sobre los tramos protegidos

Los 47 tramos que la primera pasada dejó intactos por tocar el grafo peatonal o el margen de edificios se revisaron con `pipeline/pilots/refine_guarded_sidewalk_edges.py`: el recorte se aplica en memoria y se exige que cada punto del eje de los caminos conserve cubierta de piedra con 0,30 m de margen, que no se toque la huella real de los edificios y que el pavimento no se desconecte. Cuando un tramo falla, se divide en los peldaños protegidos y se rectifica solo cada subtramo libre verificado (cuerda mínima 13,5 m).

Resultado: 33 tramos rectificados en 21 teselas (572,69 m de cuerda, 3 de ellos parciales). Quedan 14 sin tocar: 2 dentro del contorno protegido del MUPAC (geometría de autor con colisión propia), 5 donde el recorte quitaría piedra bajo un camino real, 6 donde los peldaños protegidos rompen el tramo en piezas demasiado cortas para una recta creíble y 1 cuya zona ya no es toda piedra genérica. Validación: 180 rayos antes/después sin fallos y las tres pruebas nativas de Grúa, Calderón y Pereda.

## Aceras generadas en las calles que no las tenían

`pipeline/pilots/add_missing_sidewalks.py` añade acera física (grupo 2 de `roads_mesh.bin`, mismo bordillo y faldón que el resto) a cada lado de las vías primarias, secundarias, terciarias, residenciales, `unclassified` y `living_street` (y sus enlaces) a nivel de suelo. Quedan fuera autovías y sus ramales (decisión del usuario), servicios, pistas, puentes, túneles y las vías con `sidewalk=no`. No superpone mallas: la franja se recorta contra calzada, marcas, acera existente, plataformas peatonales, edificios (+0,30 m), zonas protegidas y bocas de túnel, y solo se emite donde el terreno está a la cota de la calzada. Los grupos de asfalto y marcas quedan idénticos byte a byte. Es reanudable (`audit/<chunk>.json`). 262 teselas modificadas.

Ampliación posterior: los `highway=service` **con nombre** son calles reales (Espigón Central de Raos, Zoco Gran Santander, Barrio El Cuco...) y también reciben acera; los servicios sin nombre siguen fuera por ser pasillos de aparcamiento y accesos. 106 teselas modificadas, 64.411 m² añadidos, mismas garantías (grupos 0/1/3 idénticos byte a byte, grupo 2 solo crece). `--only` permite limitar la pasada a una lista de teselas.

Conciliación visual de cobertura: los tramos largos marcados como «otra calzada» en la auditoría (hasta 192 m) resultaron artefactos de medición en glorietas, bocas de cruce y medianas de avenidas de doble calzada (Pintor Gutiérrez Solana, Enrique Gran, Segundo López Vélez, Ciriaco Párraga, Cardenal Herrera Oria): la acera existe y es continua en las capturas. Puentes y túneles no autovía conservan su geometría de autor (el generador solo actúa a nivel de suelo y no superpone mallas).
