# Casa Pardo / El Promontorio

Recreación exterior de la villa de 1915 de Javier González Riancho, junto al Hotel Real. Torre cuadrada con cinco vanos y pináculos, torretas menores, piedra y tejados de teja. Cierre de hierro y piedra, jardines con arbolado y dos niveles de terraza. La superior se recorre a pie; no se modeló el interior. La ornamentación, el jardín y las cotas de terraza se simplificaron para el terreno original.

## Referencias y alcance

- [El Poder de la Palabra](https://epdlp.com/edificio.php?id=1663), vista alta del patio y los tejados. [MonumentalNet](http://www.monumentalnet.org/monumento.php?r=S-075000500-SAN-CSA-PAL-PRO&seo=casa-palacio-el-promontorio-santander-cantabria), fachada de la torre y terrazas desde la bahía. Street View de Reina Victoria (agosto de 2026): torre, desnivel y vegetación; el acceso alto no tiene un ángulo de calle útil. Ortofoto PNOA / IGN-SCNE, CC BY 4.0, BBOX `436709,4812775,436901,4812967`, EPSG:25830.
- `6730054VP3163B`, partes 3 a 11 en `c_32_12`. Se retiraron 261 triángulos GTAB íntegros en esa huella y en su intervalo de cota. Se dejaron las construcciones auxiliares de la parcela y el Hotel Real. No se regeneraron GTAR, GTAP, terreno ni grafos.
- `pipeline/landmarks/villa_garden_kit.py` comparte cerramientos de pendiente con vanos de paso, balaustradas de piedra con colisión y colocación filtrada de arbolado para las siguientes villas.

## Causas y verificación

- El cierre inicial quedaba a 0,047 m de una superficie nativa. Se desplazó dentro de la parcela. Distancia final de 2,020 m para geometría visible y 2,030 m para colisión de la villa y sus cierres. La vegetación queda fuera de la malla nativa y no tiene colisión.
- Una chimenea no alcanzaba el tejado; se movió la base hasta el faldón. La primera rampa se unía oblicua al muro de la terraza y frenaba al peatón. Se adelantó la rampa y se añadió un rellano a la misma cota de la terraza; subida y bajada 10/10 puntos sin salto.
- Cuatro recorridos nativos a pie de ida y vuelta (acceso norte, lateral del Hotel Real, acceso este y Reina Victoria), idénticos al control en fotogramas y saltos. F1: cuatro encuadres idénticos píxel a píxel. F5 y streaming sin duplicados. Colisiones verificadas en torre, terraza, cierre y después de recargar el bloque.
- Regeneración: `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/casa_pardo.py`; añadir `--trim-native` solo sobre la versión anterior a Casa Pardo. `python pipeline/sync_game_assets.py --mode link`. Pruebas: `CasaPardoSmokeTest.gd` y `CasaPardoCapture.gd`.
