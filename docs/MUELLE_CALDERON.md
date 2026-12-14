# Muelle de Calderón · tramo Maura–Palacete

Primera fase del borde de Paseo Pereda. Entre la plataforma artificial de Maura y el primer tramo recto al este de la estación, cambia el talud de arena/hierba del mapa por un cantil de sillería con remate, zócalo y solado. Mantiene la plataforma que sostiene la Grúa de Piedra. El encuentro oeste sigue esa plataforma original en vez de reproducir el entrante exacto de la ortofoto. El extremo este acaba en X=26 y enlaza con el siguiente tramo, aún de origen. Los Raqueros, la dársena de Puertochico, el atraque inferior, sus escaleras y las barandillas no forman parte de esta fase.

Planta: [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma) EPSG:25830 BBOX `435015,4812305,435300,4812415`, [satélite](https://www.google.com/maps/@43.461359,-3.80191,156m/data=!3m1!1e3?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D) y costa OSM 100542115. Piedra y acabado desde la [bahía](https://tufotodesantanderengrande.es/cantabria/fotos-palacete-embarcadero-santander/) y desde el [embarque y el paseo](https://redpatrimonioindustrialcantabria.org/portfolio-item/palacete-del-embarcadero/). Alturas ajustadas al plano de juego, no a un levantamiento. Se usan los PNG de baldosa y sillería de la biblioteca, no las fotos.

`c_29_11`: recorte local del GTCT existente, sin rehacer el contorno del túnel ni cambiar GTAT ni sus mapas de cotas. El recorte retira también la colisión natural bajo el nuevo solado y el talud emergido inmediatamente delante del cantil. GTAR: conserva binariamente calzadas y marcas; recorta solo las aceras artificiales que bajaban o sobresalían en el cantil. GTAP: conserva los pasos altos y recorta solo los restos bajos próximos al mismo cantil. Se retira la parte reemplazada de los dos acabados visuales `paseo_muelle` y `muelle_maura`, sin tratarlos como colisión. No cambia el Palacete, la Grúa, la estación ni el túnel.

```sh
python pipeline/landmarks/muelle_calderon.py
python pipeline/sync_game_assets.py
godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MuelleCalderonSmokeTest.gd
godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/RoadTunnelSmokeTest.gd -- centro_botin
CAPTURE_DIR=/tmp/port godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PuertoPeredaCapture.gd -- final normal
```

El peatón recorre la cara al agua del Palacete y el frente de Calderón en ambos sentidos. El control anterior fallaba en el primer recorrido en ambas direcciones por la acera GTAR que se hundía en el talud. Se comprueban ID de colisión del cantil y del solado, ausencia de terreno natural bajo la intervención, F1, F5 y descarga/recarga. Bajo F1 se conservan cantil y plataforma como infraestructura, mientras el Palacete y la Grúa se ocultan normalmente. Se vuelven a probar por separado el Palacete, la Grúa y los dos sentidos al volante por el túnel del Centro Botín. La fase no cambia el MDE lejano del mapa general.
