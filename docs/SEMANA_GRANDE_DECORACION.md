# Decoración de Semana Grande para la plaza

Recursos de rodaje de GTA Santander, no activados en el mapa general. Se desarrolló con Godot 4.6.1 en `ca9d74def420dee5674a4ec18514ee6f390ca0f8`. Sin texturas fotográficas ni música externa en este paquete. Los colores de grupos representan peñas de forma genérica y no reproducen insignias.

## GLB de intercambio

- `assets/biblioteca/local/centro/ayuntamiento/semana_grande/modelos/fiesta-plaza-decoracion.glb`: tendidos, banderolas, postes, banderas, árboles y carpas que se ven en los renders. Es una captura de la geometría en reposo. Instanciar en el origen de plaza/Ayuntamiento `Vector3(-716, 0, -38)`; no tratar como mobiliario permanente.
- `assets/biblioteca/local/centro/ayuntamiento/semana_grande/modelos/cohete-ficticio.glb`: accesorio visual, sin física, desde el origen propio. En rodaje se coloca en el balcón local `(-2.18, 12.27, 24.28)`. La malla en reposo no contiene estela ni partículas.
- `assets/biblioteca/local/centro/ayuntamiento/semana_grande/modelos/panueluco-azul-provisional.glb`: dos caras de tela; origen propio en el borde inferior. Hecho para los figurantes del episodio, no un accesorio ajustado a todos los esqueletos.

## Código y dependencias

Desde el checkout, ejecutar `python pipeline/sync_game_assets.py` y abrir el proyecto para importar los GLB. Los tres modelos de decoración están registrados en el catálogo y no se cargan durante el juego normal. `EP26PlazaFiesta.gd` es un script de rodaje, no un autoload ni un cambio a `WorldManager`. Carga los chunks existentes, la fachada v2 entregada aparte `assets/biblioteca/local/centro/ayuntamiento/modelos/ayuntamiento_fachada_v2.glb` y figurantes de `game/episode26/cast`. `EP26MirandaFilm.gd` es la base de rodaje. `EP26ZoomPreset.gd` son las cámaras de mapa del empalme con Refugio. `EP26ExportFestival.gd` reconstruye los tres GLB con `FIESTA_EXPORT=/ruta/de/salida`; al integrar decorado, montar los GLB o construir la escena dinámica, no las dos opciones sobrepuestas.

Prueba de rodaje desde la raíz: `WIDTH=432 FPS=15 TAKES=plaza_chupinazo:3.267,plaza_tumulto:3.267 CAPTURE_DIR=/tmp/sg-prueba godot --path game --rendering-method forward_plus --script res://scripts/filming/EP26PlazaFiesta.gd`. Siete tendidos, 18 banderas, 1.580 piezas potenciales de confeti y 2.009 figurantes en el ajuste del vídeo. Para modo juego no activar esa carga tal cual; probar distancia, sombras, colisiones, LOD y densidad, y evitar duplicar mobiliario o interrumpir tránsito de peatones. No se ha validado como gameplay ni como iluminación de noche.

Referencias de puesta en escena, sin incrustar las fotos: https://www.santander.es/content/comienza-semana-grande-2024-chupinazo-multitudinario y https://www.santander.es/content/alcaldesa-abre-semana-grande-2025-chupinazo-multitudinario
