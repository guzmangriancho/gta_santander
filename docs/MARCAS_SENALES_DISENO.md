# Diseño: sistema automático de marcas viales, aparcamientos y señales (borrador previo a implementación)

Estado: diseño para revisión. Sin código nuevo, sin rama, sin push. La implementación iría después en una rama local aparte, sin mezclar, con pilotos en el parking de El Camello y el del estadio del Racing. La ZBE queda fuera de momento. El carril bus solo donde el grafo tenga carriles reales para representarlo bien.

## 1. Qué se genera

1. Marcas horizontales automáticas desde el grafo de carriles (`lane_graph.json`, ya exportado por chunk con sentido, ancho y maxspeed):
   - Línea discontinua de separación de carriles del mismo sentido y continua donde el sentido lo exige (arcenes, incorporaciones).
   - Línea continua/doble central por sentido contrario, según `lanes_forward`/`lanes_backward` y ancho real.
   - Flechas de dirección en carriles de giro y en entradas a glorietas (rotación desde la tangente del carril).
   - Ceda el paso y STOP pintados en accesos a cruces con prioridad clara (el grafo ya conoce hubs y calles mayores/menores).
   - Línea amarilla discontinua (prohibido estacionar) y línea azul (zona azul) en tramos concretos por configuración, no inferidos en toda la ciudad.
   - Paso de cebra: ya existe en el booleano actual; se conserva y se alinea al mismo emisor para evitar dobles marcas.
2. Aparcamientos automáticos desde polígonos OSM `amenity=parking` (ya se recogen como `parking_apron_polys`) más las dos parcelas piloto:
   - Estacionamiento en batería o en línea según orientación y profundidad real de la parcela: plazas de 2,5 x 5,0 m, pasillos >= 5,5 m, con plazas de movilidad reducida junto al acceso peatonal cuando la parcela da para ello.
   - Marcas: delimitación de plazas, flechas de circulación interior, plaza PMR con símbolo, bordillo y entrada/salida.
   - Piloto 1: parking de El Camello (zona sardinero/el_camello, parcela ya modelada); Piloto 2: parking del estadio del Racing (zona sardinero/palacio_de_deportes).
3. Señales verticales automáticas con catálogo propio de modelos (ya hay postes y caras neutras en `assets/biblioteca/comun/modelos/carretera/`):
   - Prohibido el paso, dirección obligatoria y ceda el paso/STOP en los accesos que la geometría mande, mirando al conductor (orientación desde la tangente del carril entrante).
   - Señal de parking (P) y PMR en las entradas de los dos parkings piloto.
   - Nada de señales de la ZBE; ninguna señal inventada donde el grafo no justifique la maniobra.

## 2. Arquitectura propuesta

- Nuevo módulo `pipeline/marcas/` con tres emisores y configuración por sitio JSON (mismo patrón que `pipeline/tunnels/`): `carriles.py` (marcas desde lane_graph), `parkings.py` (layout de parcela + marcas), `senales.py` (poste + cara en catálogo y colocación).
- Salida: las marcas se escriben en el grupo 3 de `roads_mesh.bin` (capa de marcas existente, +0,026 m sobre asfalto) con `encode_chunks`, recortando lo previo solo dentro del área del sitio. Las señales van como assets de catálogo con su colisión, igual que las piezas de túneles.
- El emisor comparte el mismo criterio de ajuste de `portal_grade.py`: las marcas muestrean la malla GTAR real resultante, nunca el spline teórico, para que sigan el peralte y no floten.
- Configuración por sitio (`pipeline/marcas/sites/*.json`): qué calles llevan línea azul/amarilla, dónde hay flechas y qué señales exactas; el resto se deriva del grafo.

## 3. Reglas de corrección (para que no salgan marcas absurdas)

- Ninguna marca sobre túneles cubiertos ni rampas recién ajustadas salvo configuración explícita; en túneles solo las ya previstas por su generador.
- No pintar carriles que no caben: ancho mínimo por carril 2,6 m para línea discontinua; doble línea central solo con vía >= 6,0 m; flecha solo si el carril real >= 2,9 m.
- Carril bus únicamente donde `lanes` y el ancho real admitan un carril marcado adicional y esté en configuración del sitio; nunca inferido.
- Señal vertical solo si hay acera o borde libre a <= 1,2 m del carril y no invade paso peatonal; si no cabe, se omite y queda en el informe.

## 4. Verificación prevista

- Test headless por piloto: el coche recorre el parking, las marcas no quedan flotando (rayo a la malla), ninguna señal bloquea acera ni calzada (colisión), F1/F5/streaming sin duplicados.
- Auditoría de malla: distancia de cada vértice de marca a su asfalto < 0,03 m; recuento de señales por sitio igual a la configuración.
- Capturas cenitales del parking comparadas con la ortofoto PNOA real y capturas a pie de calle de cada señal, revisadas antes de entregar.
- Regresión: los tests actuales de túneles y de zonas tocadas deben seguir en verde.

## 5. Secuencia

1. Guzmán revisa este diseño.
2. Con el visto bueno, rama local aparte: primero `parkings.py` con El Camello, captura y prueba; después Racing; después `carriles.py` en las calles de los pilotos; al final `senales.py`.
3. Cada pieza se entrega como siempre: lámina VERSION LOCAL, bundle incremental, hashes y fuentes. Sin push ni merge hasta que Guzmán lo diga.
