# Generación automática en la isla principal

Ejecución del 15 de diciembre de 2026, sobre `331dd766`. Todo lo que se activa está dentro del polígono jugable principal y modifica solo el detalle de 181 mallas GTAR en su ruta normal. La geometría previa se preserva byte a byte, incluso en las teselas con parkings, señales y autovías ya probadas. Nada cambia en firme, colisiones, grafo, zonas, permisos de circulación, conducción ni rendimiento.

| Capa nueva | Cobertura efectiva |
| --- | ---: |
| R-101 · entrada prohibida | 1.095 señales |
| R-1 · ceda el paso | 268 señales |
| R-2 · STOP | 102 señales |
| STOP pintado | 127 marcas |
| Ceda pintado | 215 marcas |
| Flechas | 39 marcas |
| Aparcamiento nuevo | 1.000 plazas en 23 recintos nuevos |
| Bordes nuevos de autovía | 0; se preservan los ya activos |

**Calles.** Evaluadas 260 teselas con indicios OSM y datos útiles del juego. Hubo cambios en 174. Otras 74 teselas del contorno tienen malla y grafo, sin evidencia pertinente en la fuente consultada; 38 no tienen la combinación de malla, eje y carriles exigida. Las señales de dirección se cotejan con geometría y sentido explícitos; STOP/ceda exigen control dirigido y una aproximación compatible, y las flechas requieren etiquetas de giro y conectores nativos. No se rellena donde la acera no soporta el poste o el firme no cubre la marca. Se filtran nuevas señales contra las de los pilotos anteriores y la pintura no puede invadir marcas existentes. Estas señales visuales no certifican el inventario legal de la ciudad ni sus restricciones de circulación actuales. No se añadieron amarillo/azul, ZBE ni inscripciones BUS.

**Aparcamientos.** 454 objetos OSM inventariados. Se conservan Camello, Racing y Mataleñas y las tres primeras distribuciones de 70 plazas. La revisión permite un recinto en varias teselas, verifica su asfalto continuo y deja que decidan la cabida de plazas completas, el acceso y el giro, sin descartar por un rectángulo poco compacto ni por porcentaje fijo global en recintos de superficie confirmada. Se evalúan solo polígonos de aparcamiento y vías nativas de acceso, con exclusión de superficies no admitidas, accesos restringidos y recintos existentes. Cuando no hay etiqueta de superficie, se exige al menos 80% de apoyo en firme, sin indicios de cubierta, túnel u otra cota. Se preservan huecos para accesos, se sitúan primero plazas de borde, se exige pasillo conectado y se comprueba que cada resultado no pise pintura existente. De los 84 casos nuevos que llegaron al trazado, 20 añadieron 930 plazas y 64 siguen fuera por encaje, acceso o solape. Son 23 parkings nuevos de este trabajo, 1.000 plazas generadas, más los tres ya activos (26 parkings de este trabajo en total). Las distribuciones no son un levantamiento oficial de plazas reales.

Calle Alta (OSM 231613857), 215 plazas: cruza dos teselas; mide 7.796 m² y tiene 6.206 m² de firme de parking continuo en el juego. Plaza de Rubén Darío (OSM 68333891), 32: la criba anterior la rechazaba por forma pese al 84,97% de firme continuo. Palacio de Festivales (OSM 1331950784), 64: cruza dos teselas y se ha generado solo en la parte de firme con acceso validado. No se dibujan plazas de garajes subterráneos sobre la calle.

**Autovías.** Se volvió a revisar la regla repetible de borde en 546 piezas de malla. No apareció firme admisible adicional sin repetir pintura existente ni entrar en zonas excluidas. Se mantienen los pórticos, el arcén, los bordes y las medianas que ya estaban activos. Las piezas de ramal, puente, túnel, firme no fiable o estrechamiento siguen fuera de la regla de borde y no se extrapolan los pilotos específicos.

**Comprobaciones.** 181/181 mallas cargadas por Godot. 104.988 muestras de pintura vial, 1.465 apoyos de postes y 94.746 verificaciones de vértices de pintura de la revisión. Se inspeccionaron vistas de cada uno de los 20 aparcamientos recuperados y 115 sondeos de colisión (cinco por cada uno de los 23 nuevos), además del recorrido de acceso de uno de ellos (97/97); no equivalen a conducir a cada plaza ni a revisar el arranque completo desde el menú. 41 pruebas Python de los generadores. Los manifiestos y registros permiten cotejar coberturas, descartes, uniones entre teselas y fuentes.

Fuente: [© colaboradores de OpenStreetMap, ODbL](https://www.openstreetmap.org/copyright), extractos fechados y filtrados al área. La colocación usa asfalto y grafo del juego, no colores de la ortofoto. Los datos no constituyen un inventario oficial de señalización.
