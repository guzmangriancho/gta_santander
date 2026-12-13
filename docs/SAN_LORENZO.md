# Iglesia de San Lorenzo de Peñacastillo

## Referencias y alcance

- [Ficha patrimonial de Los Caminos de Faro](https://loscaminosdefaro.com/verfichas/169:iglesia-de-san-lorenzo) para distinguir nave con contrafuertes, cabecera poligonal, añadidos y torre a los pies. Ortofoto PNOA (IGN / SCNE, CC BY 4.0), EPSG:25830, `430105,4810920,430242,4811036`. En la comparativa, el recorte y orientación norte-arriba coinciden con el juego.
- Fotos de la torre y la nave de 2023-2024; satélite y tres panorámicas de calle de julio de 2026 (oeste, este y acceso a la senda). El [reportaje de 2025](https://www.eldiariomontanes.es/santander/iglesia-penacastillo-rodeada-andamios-reparar-goteras-20251022071508-nt.html) permite contrastar la cubierta y la forma del conjunto. Las vistas usadas de 2026 no muestran los andamios; no se modelaron.
- El [itinerario municipal](https://agenciadesarrollosantander.es/wp-content/uploads/2020/03/sendero-penacastillo-3-paneles-sendero.pdf), panel 3, sitúa la salida detrás de la iglesia. Se conserva el arranque original OSM `245421776`, la vuelta de Calle La Peña `245421714` y los accesos occidentales `1026175167` a `1026175170`.

## Construcción y causas

Las dos piezas nativas de Catastro `0312613VP3101A` eran volúmenes genéricos de 5 y 8,5 m sin silueta de nave ni campanario. Se retiraron únicamente 266 triángulos de ese GTAB; se conservó el registro catastral y se excluyó esa referencia de la fachada automática porque ya hay reconstrucción integral. El exterior incluye nave de seis vanos por lado, torre, reloj, chapitel, cabecera, galerías curvas y anexos. Materiales reaprovechables: sillería y teja del generador de Santa Lucía, pizarra y revoco local. Se colocaron ocho árboles fuera de la calle y del sendero. Interior no incluido.

El borde oriental del anexo ajustado a Catastro y el vuelo del tejado invadían el GTAR en planta. Se retranqueó ese borde entre 1,4 y 1,6 m y se ajustaron canalones, colisiones y vanos del anexo; no se cambió la calle. Separación mínima final respecto a calzada, marcas y sendero: 0,201 m para el modelo y 0,334 m para su colisión. La cubierta curva de las galerías se rehízo como un plano continuo para eliminar un hueco visible en la primera captura.

## Comprobaciones

- Godot 4.6.1, 120 FPS fijos: Vuelta 73/73, senda 36/36 y escaleras occidentales 19/19 en ambos sentidos. Los seis recorridos tienen los mismos frames y saltos que el control. El inicio de la senda pasa sin saltos y quedan tres saltos ya presentes en el control (dos de la vuelta, uno de las escaleras).
- F1 oculta y repone la iglesia con la capa de edificios. Aérea, frente, lateral y senda idénticas píxel a píxel en F1 entre el control y la versión final. F5 y descarga/recarga sin duplicados; comprobados los IDs y alturas de colisión de nave, torre y anexo. El suelo de la vuelta no tiene colisión del modelo.
- Construcción: `PYTHONPATH=pipeline/landmarks python pipeline/landmarks/san_lorenzo.py --trim-native` desde los datos nativos, luego `python pipeline/sync_game_assets.py --mode link`. Si el GTAB ya está recortado, regenerar sin `--trim-native`. Escenas de comprobación: `SanLorenzoSmokeTest.gd` y `SanLorenzoCapture.gd`.
