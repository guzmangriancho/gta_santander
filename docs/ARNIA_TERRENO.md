# Playa de La Arnía: terreno

Revisión en la rama `playas`. El arenal dorado y el cantil posterior ya coincidían con PNOA/MDT05 y se conservan. Lo que faltaba:

- El islote de bajamar al noroeste (MDT05 6 m), emblema de la playa junto con la rasa.
- Tramos sumergidos de la plataforma de abrasión occidental, con cotas MDT05 de 1 a 10 m.
- El roquedo estratificado del extremo oeste del arenal (MDT05 hasta 15 m), que el juego tenía como pradera baja.

Se restauran 1.099 nodos nativos de altura y colisión solo dentro de las siluetas trazadas sobre PNOA, en subida únicamente: nada baja y la arena queda intacta. Se pinta roca y espuma en las páginas 10_04, 10_05, 11_04 y 11_05 del atlas costero (con anillo de espuma que entra en 09_05 y espuma sobre el arrecife sumergido del noreste, que MDT05 no levanta). Reproducir con `python pipeline/pilots/playas_costa_quebrada.py arnia --base 0cbc3537`. Prueba: `game/scripts/tests/ArniaSmokeTest.gd`. Limitación conocida: malla de 5 m y datum de marea fijo; la rasa real solo se transita con marea baja.

Corrección posterior: la primera versión rellenaba por error huecos interiores sin cota MDT05 (fórmula de borde con signo incorrecto); el commit corrector deja esos canales bajo el mar y conserva solo las cotas reales.
