# Playa de Portío: terreno

Revisión en la rama `playas`. El arenal, la dársena interior y el cantil ya coincidían con PNOA/MDT05 y no se tocan. Lo que faltaba eran los urros que enmarcan la playa:

- Urro Mayor y su compañero al noroeste (picos MDT05 de 32 y 8 m), separados por su canal.
- El urro del noreste (pico MDT05 de 19 m), con agua abierta entre él y la punta.

Se restauran 785 nodos nativos de altura y colisión solo dentro de las siluetas trazadas sobre la ortofoto PNOA, usando las cotas MDT05; el canal entre los dos urros del noroeste y la dársena quedan bajo el nivel del mar. Se pinta roca y espuma en las páginas 07_05, 08_05 y 09_05 del atlas costero compartido, conservando el contenido anterior. Reproducir con `python pipeline/pilots/playas_costa_quebrada.py portio --base 8f6322d7`. Prueba: `game/scripts/tests/PortioSmokeTest.gd`. Limitación conocida: malla de 5 m y datum de marea fijo; los urros reales son agujas más afiladas de lo que la malla permite.
