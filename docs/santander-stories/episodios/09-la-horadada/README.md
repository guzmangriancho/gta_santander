# 09 · La Horadada

Rodaje de Santander Stories, «Años atrás». Versión publicada: 1080 × 1920, 24 fps, 1:23,67. El episodio empieza en el último cuadro limpio del 08 (Cabo Mayor), llega a La Magdalena con el salto escalonado y termina con varios segundos de ambiente sin voz. El último cuadro limpio para encadenar el siguiente episodio está en el paquete privado de producción, fuera de Git.

## Qué se puede editar

- `plan.json` ordena las tomas y fija sus cámaras, ópticas, tiempos y acciones. `generar_plan.py` permite regenerarlo desde las acotaciones legibles.
- `game/scripts/filming/Native09.gd` dirige sólo este rodaje. Construye los decorados, la barca, dos personajes animados, tres rompientes, sus crestas y espuma, el arco por separado y la baliza actual. `StormSea.gdshader` y `Coast09.gdshader` sólo se usan en esta escena. No cambia la escena jugable ni los sistemas comunes del mapa.
- `native/` conserva los modelos necesarios del decorado y vestuario. Los cuadros de enlace quedan en el paquete privado. Los GLB de la peña vienen de la geometría del proyecto en dos estados (`5cf97097e50c624c18c5b69adca851f49a9f04b5`, actual; `20a0143482c953fcda80f3fca9bf9b82d0b75a87`, arco). `split_rock.py` aísla el tramo que cae sin mover los vértices que se conservan. El vestuario es el paquete de época del proyecto. La isla de la Torre es un decorado local con el perfil derivado de MDT05 y contornos trazados con PNOA (IGN/CNIG, CC BY 4.0; https://www.scne.es/tablaProductos.html).
- `guion.md` tiene locución, estructura y fuentes. `mezclar.py` reconstruye voz, ambiente y mezcla a partir de los siete WAV en castellano del paquete privado. `alineacion/` guarda marcas por palabra y `subtitulo.ass` es la pista de la edición publicada.
- `montar.py` compone el zoom, contador, color, subtítulos y sonido. `hacer_portada.py` recompone la portada, incluido su recorte de comprobación 3:4, a partir de una captura local. La portada publicada se conserva en el paquete privado.

## Reabrir y rodar

Base del mapa usada en el rodaje publicado: `60ee48d9ddc0e424596299c4812c10f420b3c529`. Usa una copia de rodaje con esos datos si necesitas el mismo aspecto; los mapas posteriores quedan intactos y pueden producir diferencias. En esa copia prepara `game/assets_runtime/` desde `assets/` con `python3 pipeline/sync_game_assets.py --mode link`. A continuación, aparta temporalmente **sólo en la copia de rodaje** `assets/mapa/zonas/magdalena/pena_horadada/` y `game/assets_runtime/mapa/zonas/magdalena/pena_horadada/`: el director de la toma coloca los dos estados de la peña directamente y esa zona dibujaría otra copia. No hagas ese cambio en `main`. Si usas una copia fijada al mapa anterior, lleva consigo los tres archivos arriba listados de `game/scripts/filming/` o apunta `GAME` a esa copia ya preparada.

Desde este directorio, con Godot 4.7, una pantalla disponible (o `xvfb-run`), FFmpeg con libass, Python 3, Pillow, NumPy, SciPy y fuentes P052/Noto Sans Display instaladas:

```sh
# Importar el proyecto de rodaje si está recién preparado:
godot --headless --path /ruta/al/mapa/game --editor --import
# Prueba corta de la rompiente, sin consumir el rodaje completo:
GAME=/ruta/al/mapa/game bash rodar.sh prueba cede 61:65
# Rodaje de los planos del episodio:
GAME=/ruta/al/mapa/game bash rodar.sh todo
# Volver a componer la portada, por separado:
GAME=/ruta/al/mapa/game bash rodar.sh portada
python3 hacer_portada.py
```

## Montar el corte original

El rodaje de Godot y su prueba corta no requieren locuciones ni fotogramas privados. Para reconstruir el corte publicado, añade de tu paquete privado `audio/01.wav` a `07.wav` y `native/EP08-ultimo-nativo.png` a una copia local del episodio que tenga las tomas ya rodadas. Después ejecuta `python3 mezclar.py` y `python3 montar.py`. Los comandos avisan si aún falta ese material. No se incluyen enlaces, locuciones, cuadros capturados, portada terminada ni vídeo en el historial público.

Las salidas quedan en `salida/`, fuera de Git. El rodaje publicado usa Compatibility con geometría y atlas costeros del mapa a 1080 × 1920 nativos; Forward+ no produjo cuadros en el equipo de ese rodaje. El rodaje nativo va a 18 fps y la edición sale a 24 fps. La versión de publicación pesó 21.327.727 bytes (SHA-256 `f5297a5c59392162ccf901611738dcb1c4aa0871b729ec3a4cd505d3b502d96a`). Godot, los atlas, las fuentes y las versiones del codificador pueden cambiar el resultado si se vuelve a rodar o a exportar.
