# Biblioteca y Casa-Museo de Menéndez Pelayo

Zona `centro/menendez_pelayo`, ancla (-930, -79), chunk `c_27_12`. La biblioteca histórica corresponde a la parte 3 del Catastro `4427024VP3142E`; la casa, a 2 y 4. La Biblioteca Municipal y su enlace (1 y 5) quedan nativos y el MAS (6 a 8) conserva sus modelos. Recreación exterior, sin interiores ni cambio de acceso público. La biblioteca, la casa y los elementos del jardín son tres modelos y tres colisiones independientes. F1 los oculta juntos.

## Referencias y diseño

- [Turismo Santander](https://turismo.santander.es/biblioteca-de-menendez-pelayo): biblioteca de Leonardo Rucabado, estatua de Benlliure y jardín de Enrique. [Cervantes Virtual](https://www.cervantesvirtual.com/portales/sociedad_menendez_pelayo/imagenes_miscelanea/imagen/imagenes_miscelanea_01-fachada_de_acceso_a_la_biblioteca_de_menendez_pelayo_en_santander/): cinco arcos, doble escalera y remate central en Rubio. [Wikimedia Commons](https://commons.wikimedia.org/wiki/Category:Men%C3%A9ndez_Pelayo_Library_and_House-Museum): mirador de madera, alero y jardín.
- [Google Maps satélite](https://www.google.com/maps/@43.4624609,-3.8123341,156m/data=!3m1!1e3?hl=en&entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) y panorámica de Gravina como referencia, no como texturas. [PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma), IGN / SCNE, CC BY 4.0: EPSG:25830 `434226,4812462,434316,4812552`, centro en juego (-921,-67), 90 × 90 m, norte arriba. No se comprobó la fecha de vuelo. La foto documenta un jardín con obras; en el juego quedan el terreno, las jardineras y los recorridos originales.
- Cubiertas, motivos de piedra y mirador son modelados; estatua, placas y alturas ornamentales son aproximaciones. No se reprodujeron interiores, obras, mobiliario temporal ni la Biblioteca Municipal.

## Comprobaciones y causas

- `pipeline/landmarks/menendez_pelayo.py --trim-native`: recorta 69 triángulos GTAB (30 muros, 30 cimentación, 9 cubierta), no las huellas ni la información del Catastro. Una segunda ejecución no elimina más. Las fachadas automáticas excluyen los IDs exactos de las partes sustituidas.
- El primer remate del muro de Gravina invadía el borde de la calzada. Se retranqueó el quiebro y se ajustó el muro al desnivel sin introducir suelo. Distancia mínima al GTAR original en ambos chunks: biblioteca 6,982 m visual / 7,321 m colisión; casa 3,236 / 3,638 m; jardín 0,175 / 0,235 m. Sin cambios en calzada, marcas, acera, terreno ni controlador.
- `MenendezPelayoSmokeTest.gd`: cubiertas y muros sólidos, fachadas vecinas, F1, F5, carga de chunks e identificación por el collider exacto en lugar del ancla común. Recorrido en los dos sentidos frente a Rubio y por la acera de Gravina. La escalera histórica se ve y tiene colisión; no se certifica como ruta accesible ni como entrada al interior.
- `MenendezPelayoCapture.gd`: vista cenital y dos vistas de calle, con edificios activos y con F1. La cámara inicial de Gravina quedaba tras una pared vecina. Se movió a la acera frente a la casa; el vecino no se tocó.
