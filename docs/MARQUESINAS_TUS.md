# Marquesina verde de TUS

`marquesina_tus.glb` es el modelo reutilizable, con origen en el centro y frente hacia +Z. `marquesina_tus_col.glb` comparte la colisión entre paradas. El generador combina la misma malla con una placa por nombre para que la estructura y el rótulo se dibujen juntos. Para añadir una ubicación verificada, se añade su fila a `STOPS` y se ejecuta `PYTHONPATH=.:pipeline/landmarks python pipeline/landmarks/mirador_reina_victoria.py` desde la raíz.

El [inventario municipal de TUS, CC BY 4.0](http://datos.santander.es/dataset/?id=paradas-bus) identifica la parada 22 (Luis Martínez, id 169) y la 32 (Reina Victoria 129, id 191). Las fotos de calle permiten verificar la forma y la acera: [22](https://panoramax.mapcomplete.org/derivatives/cb/e9/4d/4e/52c2-47e0-b944-361120ee6ada/sd.jpg) y [32](https://panoramax.mapcomplete.org/derivatives/01/51/07/af/9db6-4dce-86e3-0391366693e4/sd.jpg). La segunda foto conserva el rótulo antiguo Luis Martínez; el juego usa el nombre municipal. El tejado de la parada 32 queda a 0,92 m de la calzada del juego. No se modifica la acera ni se deduce el tipo de marquesina a partir del listado municipal por sí solo.

## Primera ampliación

| Parada | ID municipal | Confirmación visual |
| --- | --- | --- |
| 66 Plaza Brisas | 40 | [Panoramax](https://panoramax.mapcomplete.org/derivatives/4e/54/a1/6c/8285-448b-a650-46a43482eec0/sd.jpg) |
| 130 Reina Victoria 117 | 252 | [Panoramax](https://panoramax.mapcomplete.org/derivatives/48/c8/3e/41/7b87-4678-894f-87a5bf8e71c7/sd.jpg) |

El [inventario municipal](https://datos.santander.es/api/rest/datasets/paradas_bus.json) da la identificación y el rótulo; la ortofoto PNOA marca la posición de la cubierta; las fotos de calle dan el tipo y la orientación. En Plaza Brisas el centro se ajustó unos 2,5 m hacia la calzada respecto al centro de cubierta de la ortofoto, al borde de la acera en juego, para respetar la cota y el carril bici nativo. No se alteró dicho carril, la acera ni la calzada. Las paradas 19 y 21, aunque del mismo tipo, quedan fuera de esta tanda porque su huella real coincide con el carril bici del juego.

Para regenerar solo las marquesinas: `PYTHONPATH=.:pipeline/landmarks python pipeline/landmarks/marquesina_tus.py`. El generador comprueba la distancia a la calzada y sus marcas, la cobertura peatonal y que no se ocupe la banda ciclista horneada. `MiradorReinaVictoriaSmokeTest.gd`: colisión de poste y recorrido delante de cada parada 4/4 en ambos sentidos, además de las comprobaciones anteriores.
