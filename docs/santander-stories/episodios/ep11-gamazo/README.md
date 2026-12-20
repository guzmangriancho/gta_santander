# Santander Stories 11: El barco que hacía de puerta

Rodaje de Gamazo aislado del juego. Las escenas solo se cargan al ejecutar los guiones `Gamazo*.gd` desde `game/scripts/tests`. La base de producción de la ciudad es `60ee48d9ddc0e424596299c4812c10f420b3c529`. Consulta `FUENTES-Y-RODAJE.md` para distinguir el contexto documentado del barco y la maniobra recreados.

## Rodaje y montaje

Requiere Godot 4.7, Xvfb, Python 3, NumPy, SciPy y FFmpeg con libx264 y libass. Desde esta carpeta de episodio:

```sh
python3 edit/render.py /ruta/al/mapa /ruta/a/godot --width 396 --shadows 0 --threads 2 --max-new 100 entry
```

Las tomas y tiempos están en `edit/timeline.json`. Usa `--shadows 1` en `rise`; las otras tomas de la revisión v3 usaron `--shadows 0`. La capa de ventanas, portales y balcones se construye con el catálogo y las caras nativas y se fija antes de cada toma. No se cambian los sistemas comunes del mapa. El lanzador conserva todos los cuadros existentes para poder reanudar. Para pasar al rodaje nativo 1080 × 1920 cambia las dimensiones en `timeline.json`, pon `--width 1080` y usa una carpeta de trabajo separada para evitar mezclar tomas.

El paquete de producción, separado de Git, aporta los WAV `voz/01.wav` a `04.wav`, las alineaciones por palabra, el recorte de seis cuadros del cierre de EP10 (`tomas-limpias/ancla.mp4`), las fuentes tipográficas con licencias y los intermedios verificables. Con su mezcla y tomas limpias, `python3 edit/assemble.py /ruta/al/export.mp4` reconstruye la revisión; `python3 edit/mix.py` genera la mezcla desde los WAV originales. `subs/Gamazo.ass` conserva los subtítulos ya alineados. No se incluyen másteres o enlaces de acceso privado en el mapa.
