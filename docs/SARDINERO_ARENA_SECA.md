# Arena seca de El Sardinero

La pasada del piloto separaba arena y roca a partir de la ortofoto, pero el material normal del juego no activaba ese atlas. Este arreglo recupera únicamente arena corroborada en la ortofoto PNOA del IGN y ya seca en la malla del juego. No modifica cotas, agua, colisiones ni caminos.

`python pipeline/pilots/sardinero_arena_seca.py` genera `atlas-sardinero-arena-seca.png` a un metro. Usa el canal de arena del atlas anterior como recorte, confirma el color y la continuidad de la arena en PNOA, y descarta Piquío, caminos, huellas catastrales y triángulos por debajo de 0,15 m. El shader aplica la misma textura en detalle y vista general, con atenuación en pendientes y en bordes bajos. Los pavimentos conservan prioridad.

El mapa de candidatos contiene 94.159 texels válidos, de los cuales 84.832 tienen peso alto; 60.365 de estos se sitúan por encima del corte de arena habitual (2,2 m). No equivale a un levantamiento de toda la playa ni se cambian zonas que el juego deje bajo agua.

El ajuste de la Primera junto a Piquío comprueba un recorte de 365 m de ortofoto y retoca solo suelo seco a partir de 2,4 m. Mantiene intactos el promontorio, la roca, los senderos y la forma de la orilla. La línea intermareal de la foto no se incorpora al relieve.
Fuente aérea: PNOA / Instituto Geográfico Nacional, https://www.ign.es/wms-inspire/pnoa-ma . Procedencia general de los datos: `datos_reales/manifest.json`.
