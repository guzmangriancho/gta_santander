# Mercado del Este y acceso de Bailén al MUPAC

La pieza `centro/mercado_este` sustituye el volumen genérico de la parcela `5027401VP3152E`, en `c_28_11`. Conserva las dos fachadas largas, los seis accesos de mercado, los arcos con reja radial, las carpinterías, el zócalo, los rótulos y la cubierta de zinc con lucernarios. El pavimento peatonal conecta los accesos con Hernán Cortés y Ataúlfo Argenta, y baja hacia Bailén. Las galerías de planta baja son transitables; los puestos y el azulejo están interpretados, no son copias exactas. En Bailén se puede entrar al vestíbulo de la sede bajo el mercado del MUPAC, hasta las puertas de vidrio; no se han inventado salas de exposición ni se representa la nueva sede de Puertochico.

- [Plano y fotos del mercado](https://mercadodeleste.es/plano-del-mercado/) y [Turismo Santander](https://turismo.santander.es/conoce-la-ciudad/gastronomia/mercado-del-este): seis puertas, disposición de pasillos y estructura de madera.
- [Ayuntamiento, MUPAC](https://www.santander.es/servicios-ciudadano/areas-tematicas/museos-centros-culturales/museo-prehistoria-arqueologia-cantabria-mupac): sede en los bajos del Mercado del Este. [APC](https://apcantabria.es/centenario-apc/noticias-del-centenario/777-los-periodistas-senior-han-visitado-la-actual-ubicacion-del-mupac-antes-de-su-traslado-a-puertochico): distinción entre Bailén y Puertochico.
- [Google Maps satélite](https://www.google.com/maps/@43.46243,-3.80449,156m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D), Street View de Hernán Cortés (`SH4sUvlhqRB5YmuCsy0FZw`), Ataúlfo Argenta (`OciOZ5-qLtcUu3LBJw1VUA`), Bailén (`NAiOmbUnvwK6FwyQMTaf8A`) y su esquina (`CQVnlLxW-MZB3aNwbX4jow`), agosto de 2026 y septiembre de 2025. Referencias visuales; imágenes de Google no incluidas en el juego ni en la comparación.
- [PNOA Máxima Actualidad, IGN / SCNE](https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES=&FORMAT=image/jpeg&CRS=EPSG:25830&BBOX=434889,4812415,435001,4812527&WIDTH=1008&HEIGHT=1008), CC BY 4.0. Recorte de 112 × 112 m, norte arriba. Fecha de vuelo sin comprobar.

```sh
python pipeline/landmarks/mercado_este.py # --trim-native solo sobre la malla sin recortar en el commit de Casa Pombo (81 triángulos)
python pipeline/sync_game_assets.py --mode link
godot --headless --editor --path game --import --quit
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MercadoEsteSmokeTest.gd
CAPTURE_DIR=/tmp/capturas godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MercadoEsteCapture.gd -- mercado-este
```

La prueba recorre los tres ejes norte-sur a pie sin saltar (46 m por eje), comprueba el acceso al vestíbulo, y verifica que se preservan los 75 elementos de Plaza Pombo y la instancia de Casa Pombo. Descarga y vuelve a cargar el mercado para comprobar que no se duplica.

## Corrección de la solera norte

La solera peatonal norte quedaba apoyada sobre la calzada llana de San José y bloqueaba el paso en sentido este. Se recorta al borde exacto de los triángulos de calzada nativa y se retranquea en una banda de 1,35 m siguiendo las cotas nativas de calzada y acera, de modo que nunca queda por debajo de la acera ni por encima de la calzada. En la puerta oeste, donde no existe paso rebajado nativo, una rampa a ras cubre la cara del bordillo dentro de la huella original de la solera. Los tres recorridos peatonales del mercado y el corredor completo de San José pasan; no se modifican calzada nativa ni controlador.
