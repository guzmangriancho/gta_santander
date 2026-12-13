# Piloto de derrumbes en la costa norte de La Magdalena

## Alcance
Dos conjuntos de placas fracturadas y bloques caídos en la plataforma rocosa del
flanco norte de la península, fuera de los paseos, del palacio, de Bikinis, de
los rompeolas y de las piezas curadas. No cubre toda la costa de La Magdalena:
solo los dos tramos seleccionados sobre la ortofoto.

## Método (procedural, no custom)
- Las mallas salen del mismo generador del piloto de Piquío
  (`pipeline/pilots/rocas_piquio.py::fragment`), con cuatro variantes de
  dimensiones reutilizables (`mayor`, `reborde`, `fractura`, `fragmento`,
  64 triángulos cada una) y dos bancos fracturados (`fractured_shelf`) que
  siguen los triángulos reales del terreno sin modificar la malla base.
- Las huellas de implantación, los anclajes de cada grupo, los tamaños y la
  receta de colocación son específicos del sitio, elegidos a mano sobre la
  ortofoto PNOA. No hay modelado manual de mallas ni un detector automático
  de derrumbes: es procedural con dirección de sitio, igual que Piquío.
- 17 fragmentos (10 + 7) con colisión geométrica coincidente, anclados al
  terreno (semienterrados), más 2 bancos fracturados (1.409 y 1.388 triángulos).

## Fuentes
- Ortofoto PNOA (IGN WMS Inspire): https://www.ign.es/wms-inspire/pnoa-ma
  BBOX EPSG:25830 437292,4812770,438282,4813720 → huellas y morfología de la
  plataforma. La ortofoto muestra formas, no fecha ni origen del derrumbe: no
  afirmamos que estos bloques sean un desprendimiento histórico concreto.
- Guía geológica Geolodía Cantabria (SGE/USAL):
  https://sge.usal.es/archivos_pdf/gdia13_cantabria_trip_guia.pdf — calizas y
  margas del Cretácico inferior en plataforma continental.
- Anexo Santander, Geoparque Costa Quebrada:
  https://geoparquecostaquebrada.com/wp-content/uploads/2026/07/Anexo-Santander.pdf
  — calizas grises resistentes de La Magdalena.
- Fracturación, bancos erosionados y bloques caídos:
  https://sge.usal.es/archivos_pdf/geolodia21/guias_geolodia21/gdia21guia_cantabria.pdf

## Mediciones
- Bloque mayor: 13,5 m de anchura nominal; relieve expuesto máximo 5,28 m y
  5,04 m sobre la superficie anterior. Fragmento mínimo 0,62 m.
- Distancias mínimas medidas sobre todos los objetos: 27,09 m al pavimento
  nativo (banco 0), 32,60 m a centros de objetos curados (banco 0),
  110,49 m a huellas reservadas (banco 1).

## Reproducción
    python pipeline/pilots/rocas_magdalena.py
Determinista (semilla fija): regenera GLB, `objetos.json` e índice con bytes
idénticos.

## Pruebas
- `MagdalenaRockfallSmokeTest.gd`: 19 colliders cargados (17 fragmentos + 2
  bancos), superficie expuesta sondeada en cada uno, recarga sin duplicados,
  descarga/recarga por streaming.
- Regresión: Magdalena, PiquioRockPilot, PiquioCasino, Maremondo, Chiqui,
  Mesones, MatalenasPlaya, MatalenasParque. Todas en verde.

## Limitaciones conocidas
- Los dos tramos tratados ocupan una parte pequeña de la península; el resto
  de la plataforma sigue con los bordes pálidos y escalonados de la malla base.
- El segundo grupo queda lejos de la cámara baja de referencia y se lee peor.

## Revisión 2: más costa, transiciones y orilla

La revisión de Git confirmó que la v1 de derrumbes no revirtió ni las alturas
ni la máscara del alisado aprobado (`179f8d8`). Parte del dentado sí venía de la
máscara: comparaba la altura del nodo de 5 m más cercano contra tres cortes
bruscos, recortando a cuadrados la roca y dejando asomar una franja de arena
sobre el acantilado. La otra parte era el contorno residual de la malla de 5 m.

- Se conserva el alisado aceptado como base. Sobre él se suavizan solo 2.102
  vértices en el pie del acantilado (máx. 2,65 m; mínimo 9,49 m al pavimento y
  10,03 m a la unión de zonas protegidas y edificios). Las 14 costuras con
  baldosas vecinas coinciden exactamente. No se mueve el mar ni se toca la
  geometría del palacio, Bikinis, los espigones ni los accesos.
- La capa `atlas-mag-cliffs.png` usa distancias continuas a las huellas
  de PNOA, sin recorte por vecino. El material ya se activa en el juego en
  las dos mallas de terreno, no solo en la captura. La arena se funde por
  altura y pendiente sin invadir la roca. La geometría y máscaras originales
  siguen fuera de la revisión en los demás tramos del juego.
- Hay 233 fragmentos (132 en el norte y 101 en el este/punta, con corte en
  Z=-905), frente a 17, más los dos bancos. Se instancian las mismas cuatro
  mallas, no se agregan modelos de fragmentos ni se usan fotos como texturas.
  Relieve expuesto medido: 0,56–6,77 m. Distancias mínimas de las huellas:
  pavimento 8,79 m, centros curados 10,73 m, perímetros reservados 8,26 m,
  huellas catastrales de edificios 14,08 m.
- Sigue quedando dentado visible al noroeste junto al área protegida y algo
  en las puntas con roca muy escarpada o islotes; la malla sigue a 5 m. No se
  rellenan playas, zonas de acceso, edificios ni rocas sumergidas.

Reproducción: `python pipeline/pilots/magdalena_cliffs.py && python
pipeline/pilots/rocas_magdalena.py`, con el commit publicado `c9ff601` de base. La prueba de
colisión comprueba 235 cuerpos expuestos con rayos, el material de cobertura
activo en el juego normal, recarga sin duplicados y streaming ida y vuelta.

## Revisión 3: costa noroeste y materiales procedurales

El escalonado del noroeste se corrige en 222 vértices de la orilla (contados
sin duplicar costuras), con un cambio máximo de 1,20 m, sobre la v2. El borde
marino de la reserva amplia del acuario ya se puede suavizar, pero el terreno
alto, los edificios nativos, los objetos curados y los caminos siguen
protegidos. La pasada se queda a 10,87 m del pavimento y a 10,88 m de las
huellas y objetos protegidos de esta pasada. No se altera el nivel del agua.

El material de roca usa lastras grises alargadas y estratos de espesor
variable, con juntas interrumpidas, microfacetas y oscurecimiento en el pie.
El contacto de la roca parte de la máscara a escala métrica y se corta de
forma irregular y angular; la arena conserva la transición más suave, sin
ondas nuevas. La hierba varía en zonas anchas, con cambios de tono controlados
por pendiente y exposición. Los 233 fragmentos y los dos bancos se mantienen;
solo se ajusta su paleta para acercar los fragmentos al gris de la caliza.

Referencias visuales: ortofoto del PNOA (IGN) y [foto aérea de Fernando Moro
publicada en El Tomavistas de Santander](https://eltomavistasdesantander.com/2014/01/19/los-acantilados-de-la-peninsula-de-la-magdalena-desde-otro-punto-de-vista/).
El patrón toma como referencia las lastras y las juntas visibles y la
alternancia de calizas y margas descrita en la [guía de Geolodía
Cantabria](https://sge.usal.es/archivos_pdf/gdia13_cantabria_trip_guia.pdf).
No se incorpora ninguna foto al juego. Las vetas dan detalle visual:
no son relieve de colisión ni un levantamiento de los estratos reales.
Capturas de motor: `mag-top`, `mag-rock`, `mag-east` y detalle de `mag-east`.
Reproducción: la misma orden de la revisión 2; verificada byte a byte.
Regresiones de terreno, colisión y streaming: 9 de 9 en verde.

## Revisión 4: geometría en el contacto con el agua

27 tramos de lastras bajas y quebradas se encajan sobre la base de la v3.
El generador toma la curva de 0,025 m de los triángulos del juego, no una
estimación de marea de la ortofoto. Las lastras cambian de ancho y altura,
con juntas, huecos entre bancos y una cara húmeda más oscura. El lado de
mar entra bajo el agua y el lado de tierra se encaja en la base. No hay una
banda continua; se descartan tramos sin relieve expuesto y se mantienen
las playas, el terreno, los derrumbes anteriores, los accesos y el agua.

Son 4.915 triángulos visibles y la misma geometría para colisión, con
carga por zona. Separación mínima de sus huellas: 9,09 m de pavimento,
10,63 m de edificios catastrales y 9,11 m de centros de objetos curados.
La prueba de motor encontró colisión expuesta en los 27 tramos, 26 con al
menos 0,35 m sobre el terreno y un máximo de 1,51 m. Verifica recarga sin
duplicados y streaming ida y vuelta. Regresión: 10 pruebas en verde.

Reproducción desde la base de la v3: `python pipeline/pilots/magdalena_rock_toe.py`.
Capturas: vista `mag-top` y detalles de `mag-rock` y `mag-east`, con el mismo
encuadre de control. La mejora se aprecia mejor cerca del agua; a distancia
se conserva la silueta general y aún se ven huecos lisos entre las lastras.

Regeneración del conjunto publicado desde la rama `mejora-terreno`:

```sh
python pipeline/pilots/rocas_piquio.py
python pipeline/pilots/rocas_piquio_pared.py
python pipeline/pilots/magdalena_cliffs.py
python pipeline/pilots/rocas_magdalena.py
python pipeline/pilots/magdalena_rock_toe.py
```

Conservar el padre `c9ff601` en el historial: contiene la malla base que
lee el generador de la Magdalena, incluso si la rama se clona de nuevo.

## Roca húmeda y musgo junto al agua

Solo en la plataforma rocosa de la Magdalena: una franja de salpicadura
oscurece la caliza y reduce la rugosidad visual por debajo de 2,9 m, con
manchas pequeñas verdosas en recovecos bajos. La máscara existente evita
aplicarla a la arena o a las laderas de césped. Las 27 lastras usan el mismo
relieve y reciben tintes procedurales por vértice y materiales menos mates
en la cara húmeda. No cambia la cota del agua, la colisión ni la malla base.

Reproducir con los cinco pasos anteriores. Para aislar solo el cambio del
terreno en capturas de comparación, añadir `dry-control` a `mag-rock` o
`mag-east`; para recuperar también el color anterior de las lastras, usar
el padre del commit (que conserva exactamente los mismos encuadres).

## Espuma local en la orilla rocosa

Una textura de distancia a 0,5 m sigue la orilla de juego, incluidos los
salientes de las lastras, y se limita al lado del agua junto al trazado rocoso.
El material del mar dibuja crestas pequeñas, irregulares y animadas; no
modifica la superficie ni simula olas físicas o mareas. La espuma pierde
contraste con la distancia, no se aplica al arenal ni a otras zonas y no
requiere otra malla de mar.

Tras regenerar terreno y lastras, ejecutar `python pipeline/pilots/magdalena_foam.py`.
`CoastMaterialPilotCapture.gd` admite `foam-control` para comparar con la
espuma apagada y `foam-second` para congelarla en otro momento.

## Grano triplanar y normales de cerca

La caliza de la plataforma reutiliza el atlas de grano con tres proyecciones
según la orientación de la superficie. La mezcla evita estirar el grano en
las caras inclinadas. El relieve fino cambia la normal de iluminación, no
la geometría ni la colisión. Se atenúa según el tamaño del píxel en el mundo
y no se aplica a arena, césped ni modelos curados. No añade texturas ni
afecta al agua. `mag-rock grain-close` guarda el detalle norte; añadir
`grain-control` para el encuadre sin el efecto.

## Rugosidad de vértices en la plataforma rocosa ancha

60 vértices únicos en dos chunks, con un cambio máximo de 0,46 m. Se usa
la cuadrícula existente de 5 m y se ajustan su malla de suelo, alturas de
colisión y normales en conjunto. El patrón oblicuo acompaña la dirección
de las lastras. Solo en roca baja y tendida, fuera de las guardas de
pavimento, edificios, objetos, playa y derrumbes. Los vértices modificados
partían de 3,92 m o más, fuera del pie mojado. La silueta no cambia a
ras de agua. La variación es deliberadamente discreta, no nueva topología.

Añadir `python pipeline/pilots/magdalena_platform_relief.py` después de las
lastras y antes de la espuma. Usa la malla del padre publicado `02c926f`
para que la pasada sea idempotente. El test `MagdalenaPlatformSmokeTest`
comprueba con rayos dos cotas realmente modificadas.
