# Palacete del Embarcadero · Muelle de Calderón

Sustituye el bloque genérico del Catastro `5226403VP3152E`, sus dos partes en `c_29_11`, por un solo edificio. Reproduce el acceso del paseo, la fachada al agua, la cubierta octogonal de teja blanca y azul, el cupulín, los torreones y el porche al agua. El vestíbulo llega hasta la puerta acristalada: no hay sala interior jugable. Molduras y alturas de detalle estimadas con fotos, no levantamiento métrico.

- [Palacete del Embarcadero, Autoridad Portuaria](https://www.puertosantander.es/es/palacete-del-embarcadero) y [rehabilitación de 2024](https://www2.puertosantander.es/es/noticias/la-autoridad-portuaria-presenta-un-palacete-del-embarcadero-mucho-mas-funcional-tras-ser): foto de acceso norte, materiales, cubierta y fachada conservadas tras la obra.
- [Red de Patrimonio Industrial](https://redpatrimonioindustrialcantabria.org/portfolio-item/palacete-del-embarcadero/): dos fachadas, fotos de tejas en escama y veleta, perfil de torreón y plano histórico de cubierta. El acabado cerámico se dibuja de cero, sin aplicar fotografías al modelo.
- [OSM, vía 90027905](https://www.openstreetmap.org/way/90027905), [satélite](https://www.google.com/maps/@43.461359,-3.80191,156m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) y [PNOA](https://www.ign.es/wms-inspire/pnoa-ma), EPSG:25830, BBOX `435085,4812319,435171,4812405`: fijan planta, eje y separación de la estación contigua. Ancla XZ `(-64, 78)` y umbral Y≈4.01 m contra el acceso existente.

El edificio no altera el paseo, las calzadas, la plataforma ni el borde del agua. Se retiran 226 triángulos de aquella huella GTAB y sus dos fachadas/ocultadores nativos, sin recortar la estación ni edificios vecinos. Los GLB visible y físico distan al menos 23.70 m de la calzada y 0.95 m de los triángulos GTAP/GTAR de acera; descansan en el suelo nativo de la parcela. El borde bajo de muelle sigue como estaba. Un desvío hacia la orilla exterior encuentra el mismo escalón nativo de acera antes y después; la ruta ligeramente más interior, al pie de la fachada, pasa en ambos sentidos en los dos estados. El porche al agua es transitable entre pilares.

```sh
python pipeline/landmarks/palacete_embarcadero.py --trim-from c42248476f27620284a31f97a248ecf8d3c3bd41
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PalaceteEmbarcaderoSmokeTest.gd
CAPTURE_DIR=/tmp/palacete godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PalaceteEmbarcaderoCapture.gd -- final normal aerea
```

18 pruebas del sitio final y cinco de control. La aérea norte arriba F1 del final y la de la base tienen los mismos píxeles. Para el control de rutas, ejecutar el script en el padre con `-- baseline`. Capturar un ángulo por ejecución, con la misma cámara en base y final.
