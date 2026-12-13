# Hotel Chiqui y mirador de la Segunda Playa

## Fuentes y alcance

- [Hotel Chiqui](https://www.hotelchiqui.com/es/), Av. Manuel García Lago 9. La planta del hotel corresponde a la referencia catastral `6447801VP3164E`, chunk `c_31_16`. La fachada de balcones y la entrada de Panorama miran al paseo. Se recrea el exterior completo, no el interior.
- [Google Maps, satélite](https://www.google.com/maps/search/Hotel+Chiqui+Santander/): relación entre el hotel, la vuelta de García Lago, la plataforma pública y la costa. Street View, julio de 2026: portal, zócalo, balcones, núcleo acristalado, cubierta de pizarra y buhardillas desde el n.º 7 (`XtUpmllcRLa_JIr_SqTm5A`); isla, borde del mirador, plataforma escalonada y barandilla desde el n.º 9 (`TSe3mgAo0ggZNZqT2q6kSQ`). Contraste visual, sin extraer texturas ni reutilizar capturas de Google.
- [PNOA Máxima Actualidad, IGN/SCNE](https://www.ign.es/wms-inspire/pnoa-ma), CC BY 4.0. GetMap en EPSG:25830, `436244,4814480,436404,4814640`, 960 × 960, norte arriba. El hotel y su terraza están separados del extremo redondeado del paseo. Se usó la ortofoto en la comparativa, no como textura.
- [MDS de Cantabria, 2018–19, sin vegetación](https://geoservicios.cantabria.es/inspire/services/MDT/MapServer/WCSServer): capa `Altitudes_MDS_2018-19_sin_vegetación`, muestra cuadrada de 160 m a 1 m. La terraza se lee a unos 9,6 m, la mayor parte de la cumbrera a 25–26 m y el núcleo central a 27–29 m. La plataforma costera está en torno a 5–6 m. Son alturas absolutas aproximadas; los accesos se ajustan a la cota del suelo del juego.
- [Reforma de la terraza, MMIT Arquitectos](https://www.mmitarquitectos.es/proyecto/hotel-chiqui-santander/): piscina alargada y terraza privada, sin un supuesto paso público por el hotel. [Ruta municipal hacia Cabo Mayor](https://turismo.santander.es/que-hacer/rutas-por-santander/cabo-mayor): el mirador está delante del hotel; la senda de Mataleñas arranca aparte, tras volver hacia la rotonda y subir. No se rehace la senda ni el acantilado completo en esta ficha.

## Construcción

- `hotel_chiqui`: edificio entero, con planta baja, alas de balcones, núcleo acristalado, aleros cerrados por debajo, tejado inclinado, buhardillas, terraza y piscina. Los materiales y el rótulo se generan en Python. El acceso del restaurante, el mobiliario, los perfiles de cubierta y el relieve inmediato del talud se simplifican. No se cambia el terreno original ni la anchura de las calles o aparcamientos.
- `chiqui_mirador`: plataforma, remate del murete sobre el mar, barandilla colisionable, gradas bajas, banco de piedra y busto simplificado en su isla. El pavimento se limita al hueco sin GTAP ni GTAR. El borde queda enrasado con la cota de la superficie peatonal original, sin una capa paralela encima. La costa y estacionamiento del juego se conservan aunque no coincidan con la foto en todos sus detalles.
- La huella catastral del hotel se utiliza para retirar solo su representación GTAB, incluidas las variantes lejanas, y sus fachadas automáticas. Primera pasada: 500 triángulos del grupo 1, 500 del 9 y 184 del 10. Segunda pasada: cero. Ni viario, ni marcas ni mallas peatonales entran en el cambio. Separaciones mínimas frente al GTAR: hotel, 2,149 m visual y 5,008 m colisión; mirador, 1,608 m en ambos.

## Fallos observados y revisión

1. La cubierta abierta por debajo dejaba ver cielo en los aleros. Se cerró la cara inferior, se ajustaron las chimeneas y se unieron cuerpo y cornisa. Se inspeccionaron las vistas finales con culling y cubierta visibles.
2. El MDT de 5 m subía dentro del mirador y hacía desaparecer parte del pavimento. Elevar toda la plataforma sin atender al GTAP dejaba un escalón de retorno. Ahora la altura parte del borde de la acera y cambia hacia dentro del nuevo suelo, sin editar un solo triángulo de la acera. Se recorrieron ambos accesos en los dos sentidos sin saltos. En la grada escalonada se registró un salto de subida y ninguno de bajada; el recorrido llano no cruza la grada.
3. Los tubos separados dejaban alturas sin colisión frente al mar. Se añadió una cara de colisión dentro del volumen de la barandilla y se comprobó el impacto desde el interior a media altura. El solado y el hotel devuelven los IDs esperados y las dos piezas se cargan una sola vez, también con F5 y tras salir y regresar al chunk.
4. Calzada, vuelta del aparcamiento y paseo se recorrieron con el peatón en ambos sentidos con y sin la zona. En las rutas nativas, mismo resultado que el control. Cinco pares de imágenes F1 son idénticos píxel a píxel; con edificios activos se cotejaron aérea y vistas a ras de calle y mirador. No se midió rendimiento.

## Repetir

```sh
PYTHONPATH=pipeline/landmarks python pipeline/landmarks/hotel_chiqui.py --trim-native
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ChiquiSmokeTest.gd
CAPTURE_DIR=/tmp/chiqui godot --path game --rendering-method gl_compatibility --script res://scripts/tests/ChiquiCapture.gd -- hotel-chiqui
```

Para el control F1, usar el mismo script y restaurar las cuatro piezas de registro/base desde `5f06877`: catálogo de assets, índice de zonas, `c_31_16/buildings_mesh.bin` y `FacadeBuilder.gd`. Renderizar con un nombre que contenga `f1`, tanto en control como en resultado. El smoke test acepta `-- control` para comparar solo los recorridos nativos. La generación requiere NumPy, Pillow, Shapely >= 2.1 y SciPy.
