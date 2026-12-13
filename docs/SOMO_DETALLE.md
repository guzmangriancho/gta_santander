# Ajuste fino de la arena de Somo

## Alcance

Este cambio restaura una faja continua de 1,33 km del frente de Somo que el
terreno anterior dejaba bajo el mar. Solo sube el terreno nativo que estaba
por debajo de 0,20 m y conserva intacto todo el terreno seco, las calles,
los caminos, las edificaciones, la roca caliza y el nivel del agua.

* 4.813 vértices de terreno fino de 5 m en siete bloques cargados.
* 2.766 vértices pasan de inundados a secos en una única faja continua.
* 47 vértices actualizados en el relieve de vista general.
* Extensión conservadora máxima medida: 70,66 m desde la línea anterior.
* Seis páginas locales RGBA de materia costera se vuelven a calcular desde el
  relieve final y comparten los mismos 12 m de halo con sus vecinas.

La extensión sale de la coincidencia entre arena clara continua en la
ortofoto PNOA y una altura positiva del MDT05. No es una pretensión de línea
de pleamar ni de batimetría marina; el hombro bajo el agua es una transición
de juego y no inventa fondos marinos. Las condiciones se atenúan antes de los
extremos para no alterar el resto de la pasada regional.

## Fuentes

* Ortofoto PNOA más reciente, WMS INSPIRE del IGN:
  https://www.ign.es/wms-inspire/pnoa-ma
* Modelo Digital del Terreno PNOA de 5 m, IGN.
* Somo y Loredo en OpenStreetMap:
  https://www.openstreetmap.org/way/516058323 y
  https://www.openstreetmap.org/way/40627479
* Solicitudes exactas y atribución: `datos_reales/manifest.json`.

## Verificación

* `pipeline/pilots/somo_playa_detalle.py --audit <salida> --apply-draft`
  se ejecutó dos veces sobre el mismo árbol; todas las salidas rastreadas son
  idénticas byte a byte.
* El control geoespacial encontró cero calles, zonas peatonales o huellas
  catastrales intersectadas por la faja modificada.
* Los 24 bordes vecinos de máscaras y los 24 bordes y heightfields de los
  bloques de terreno coinciden; las normales cambian menos de 0,04.
* Los 708 árboles existentes comprobados en el sector no quedan afectados por
  los nuevos triángulos.
* `SomoDetalleSmokeTest.gd` pasa nueve sondas físicas en tierra nueva, 45
  muestras de una transecta transitable con pendiente máxima de 0,113 m por
  1,27 m, conservación de la duna interior y del agua exterior, y carga y
  descarga de colisiones sin duplicados.
* `CostaProceduralSmokeTest.gd` pasa sin tocar la excepción conocida de la
  pasada regional.
