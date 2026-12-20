# Episodio 10: El gran incendio de Santander, 1941

Revisión de las cubiertas de la plaza Porticada y del alcance del zoom. El máster vertical queda en 1080 × 1920 a 30 fps y 76,367 s. El estilo y los encuadres originales se conservan. Las fuentes completas del montaje y los másteres se guardan en el archivo privado del propietario, no en este repositorio de código.

## Rodaje del mapa

El mapa de partida fue `60ee48d9ddc0e424596299c4812c10f420b3c529`. Sincroniza los assets, importa el proyecto de Godot 4.7 y usa `game/scripts/tests/EP10HorizonCapture.gd`. El equipo de rodaje usó **Compatibility**. Los planos aéreos mantienen toda la geometría catastral disponible dentro del encuadre y la superficie y calles nativas. Las calles largas cargan los volúmenes reales de fondo sin activar cerca de cámara más colisiones ni más instancias de fachada. La bruma distante suaviza el horizonte. No hay cambios en el streaming del juego normal.

| Planos | `WARM` | `WIDE` | Argumento del rodaje |
| --- | --- | --- | --- |
| Inicio por Cádiz | `CADIZ` | `STREET` | `cadiz:78:2` |
| Ascenso, aéreo y bajada | `CADIZ` | `AIR` | `ascenso:32:1,alto:152:6,descenso:34:1` |
| Calvo Sotelo | `PLAZA` | `STREET` | `calvo:92:5` |
| Plaza y soportales | `PLAZA` | sin definir | `plaza:191:6,soportales:139:6` |
| Pórtico | `PLAZA` | sin definir | `portico:127:6` |

Usa `W=1080`, `FPS=30`, `PREWARM=1`, `SHADOWS=1`, `FAST_WARM=1` para los planos `WIDE`, y un `SHOOT` distinto del material original. El argumento `--script res://scripts/tests/EP10HorizonCapture.gd` se pasa a Godot con `--rendering-method gl_compatibility`. El script entrega varias muestras por segundo; el montaje original interpola entre muestras a 30 fps. Los cinco planos de distancia se rodaron con 150 muestras nativas. Se verificaron el cuadro aéreo, los extremos de las calles y el render final.

Los scripts de montaje de esta carpeta se copian al directorio del editable privado (donde están `plan-fhd.json`, `montar-fhd.py` y las fuentes). `empalmar-porticada.py` conserva el audio y las tomas intactas al sustituir solo las cuatro tomas de la Porticada. `empalmar-distancia.py` sustituye las cinco tomas de distancia sobre ese resultado. Ambos usan PyAV y verifican los paquetes y el tiempo. `portada-v4.py` vuelve a componer el título y filetes sobre la imagen limpia original sin modificar su encuadre.
