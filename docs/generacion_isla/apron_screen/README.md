# Pintura sobre firme existente: Calle de Gerardo Diego

Diagnóstico sin cambios en el mapa. Las ortofotos IGN/PNOA enlazadas en `sites.json` muestran las filas exteriores, el carril que las alimenta, pasos en ambas bocas y franjas plantadas. En el juego se ve asfalto continuo entre las dos vías. El firme dentro de los polígonos de las plazas no basta para trasladar esas filas con solo pintura.

| Vía OSM | Área con firme dentro del polígono | Fondo máximo medido | Resultado |
|---|---:|---:|---|
| 1382373675 | 74,86 % | 4,467 m | 0 plazas |
| 1382373676 | 61,93 % | 4,269 m | 0 plazas |
| 1382544127 | 39,91 % | 2,996 m | 0 plazas |

La orientación sigue los polígonos que representan las plazas en batería, compatibles con la ortofoto. Se mide el firme continuo cada 0,20 m como máximo. Una plaza de 2,5 × 5,0 m necesita 5,0 m de fondo continuo a lo largo de frente completo, antes de comprobar la maniobra. Mover las plazas a la parte asfaltada que queda fuera de esos polígonos invadiría la zona de maniobra o de separación, y no se hace. Falta reproducir la geometría exterior del firme y su separación del carril principal si se quiere recuperar estas tres filas.

```sh
python -m pipeline.marcas.existing_asphalt_aprons --base /ruta/al/base \
  --sites docs/generacion_isla/apron_screen/sites.json \
  --out /ruta/nueva/fuera/del/base
python -m unittest pipeline.marcas.test_existing_asphalt_aprons
```

Con el firme actual, el único resultado es `screen.json`, sin mallas generadas. Para otros sitios, un positivo necesita el servicio nativo, dos bocas y polígonos documentados del pasillo y zonas protegidas. Los completos fuera de pasos, medianas, bocas y marcas existentes prueban además una maniobra sin invadir otra calzada. La etapa positiva es una previsualización no activada: sus reglas de colocación y descarte se probaron con geometría sintética, pero aún no con un caso real positivo. No usarla como cobertura aplicada.

Fuentes: polígonos de [© colaboradores de OpenStreetMap, ODbL](https://www.openstreetmap.org/copyright) por identificador en `sites.json`; ortofotos IGN/PNOA en el mismo archivo. Se conserva el firme, los bordillos, la mediana, las bocas, los pasos y la señalización existentes.
