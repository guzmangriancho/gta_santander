# Rendimiento de GTA Santander

Actualización: [tirones de streaming, pausa con Esc y diagnóstico](RENDIMIENTO_STREAMING.md).

## Qué cambia

En el menú principal, abre **Gráficos** antes de pulsar **Jugar**. Hay tres perfiles y puedes ajustar por separado la distancia de detalle, la resolución 3D, las sombras, las texturas de biblioteca y el material del terreno. Los cambios se guardan al pulsar **Guardar**; **Cancelar** no los cambia. F8 sigue cambiando la distancia durante el juego y F9 alterna la oclusión.

- **Equilibrado** sigue siendo el predeterminado. Conserva resolución 3D nativa, MSAA 2×, texturas originales, material detallado del terreno, sombras de cuatro cortes, y radio de detalle medio de 1.850 m. No cambia el renderizador ni el mapa.
- **Gráfica integrada** limita el radio de carga de geometría detallada a 900 m, conserva el terreno simplificado de fondo y mantiene la carga anticipada de colisiones al conducir. Renderiza a 70 % de ancho y alto, usa dos cortes de sombra, limita las texturas de biblioteca a 512 px de lado mayor y usa un material de terreno con menos detalle. Puedes subir la resolución al 85 % o conservar el terreno detallado sin renunciar a los demás ajustes.
- La resolución 3D no escala el texto ni el HUD. El límite de texturas solo afecta a los PNG que carga `AssetCatalog`, también los mapas de normales. Verificado con el asfalto de 1.024 × 1.024 a 512 × 512 en color y normales, sin modificar los archivos. No afecta a texturas dentro de los GLB ni a las máscaras del terreno. Menos píxeles por textura no equivale al mismo ahorro sobre toda la RAM.
- El terreno simplificado usa las mismas mallas, alturas, máscara de propiedad de teselas y geometría de agua en túneles. Conserva el pavimento general y los colores de terreno; reduce los efectos de césped, playas, roca y espuma. No es visualmente equivalente a Detallado.
- El arranque espera a las colisiones de la zona inmediata antes de entregar el coche. El resto se carga en segundo plano y el mapa puede seguir preparándose después de la entrega. No se baja la frecuencia de física ni se modifican las mallas de las carreteras.

## Arranque medido

Godot 4.7 estable (`5b4e0cb0f`), Linux, 1 vCPU Intel Xeon Platinum 8375C a 2,90 GHz, 1.993 MiB de RAM y sin swap ni GPU física. Salida real desde Paseo de Pereda, coche quieto. `Control` es desde Jugar hasta que la escena entrega el control, con un rayo que confirma suelo bajo el coche. `Cola a cero` es el tiempo hasta que el juego informa que se han resuelto las cargas de su radio configurado. RSS es el máximo del proceso reportado por el SO; no mide VRAM. Una ejecución principal por fila, salvo donde se indique.

| Versión y perfil | Render | Control | Cola a cero | RSS máximo |
|---|---|---:|---:|---:|
| `f7ca6cc`, main de referencia, configuración original | Sin render | No; el SO lo terminó por falta de RAM, tras 81,0 s de proceso | No llegó | 1.811 MiB |
| Rama sobre `f7ca6cc`, Gráfica integrada final | Sin render | 8,01 s | 9,62 s | 823 MiB |
| Rama sobre `331dd766`, con las mallas nuevas, Gráfica integrada | Sin render | 7,95 s | 9,59 s | 825 MiB |
| Rama sobre `331dd766`, con las mallas nuevas, Gráfica integrada | OpenGL por CPU | 11,48 s | 16,47 s | 1.660 MiB |

La prueba gráfica sobre `331dd766` produjo una captura real del coche, calzada y minimapa, y 1,33 FPS en la muestra de 12 cuadros tras asentarse la carga. El tiempo al control no es el tiempo al primer fotograma visible. El valor de 81,0 s es un fallo, no un tiempo de carga ni un denominador para calcular una mejora. Cambian el radio y la calidad en la comparación con el main original: no se está cargando la misma cantidad de detalle. Los ocho chunks con el perfil corto no son todo el mapa.

## Impacto aislado en FPS

Rama con base `f7ca6cc`, mismo encuadre y cámara fijos en Pereda, mismos ocho chunks, terreno simplificado y texturas de biblioteca hasta 512 px. Ventana de 1.280 × 720, sin MSAA. OpenGL 4.5 Compatibilidad, Mesa 23.2.1, `llvmpipe` LLVM 15.0.7; **todo se renderizó en CPU**. Después del arranque y del fundido del menú, se descartaron cuatro cuadros tras cada cambio y se midieron 12 cuadros por condición. El segundo nativo revisa el efecto del orden; p95 es orientativo con esta muestra.

| Resolución interna | Sombras | FPS medios | P95 del cuadro |
|---|---|---:|---:|
| 100 % | Bajas | 0,97 | 1.048 ms |
| 70 % | Bajas | 1,25 | 804 ms |
| 70 % | No | 1,71 | 588 ms |
| 100 %, repetición | Bajas | 0,97 | 1.040 ms |

En esa prueba bajar solo la resolución elevó los FPS cerca de un 29 %; apagar después las sombras, otro 37 % respecto a 70 % con sombras. **No son los FPS del main anterior ni una previsión de la iGPU.** En una prueba visual adicional del mismo encuadre con terreno detallado, 55 % y sombras apagadas, la cola llegó a cero en dos intentos (43,93 y 48,19 s) pero no se obtuvo una captura posterior a la transición en ninguno dentro del límite de 108 s de proceso. No hay comparación visual fiable para atribuir la palidez de la captura a un material. El equipo tampoco permite comparar Direct3D o Vulkan en una iGPU física. La prueba del predeterminado verificó ajustes y colisión al entregar el juego, no que cargara todo su radio en esta máquina.

## Repetir en un PC con iGPU

Usa la misma versión de Godot y ejecuta desde la raíz del repo. Importa el proyecto una vez si es un checkout nuevo (`godot --headless --path game --editor --import`). Si Godot no está en el PATH, sustituye `godot` por la ruta al ejecutable. Las opciones siguientes no cambian tus gráficos guardados:

```text
godot --path game --resolution 1280x720 --disable-vsync --script res://scripts/tests/WorldPerformanceBench.gd -- --graphics=balanced
godot --path game --resolution 1280x720 --disable-vsync --script res://scripts/tests/WorldPerformanceBench.gd -- --graphics=low
```

Haz una pasada de calentamiento y tres comparables por perfil, con el mismo renderizador y las demás aplicaciones cerradas. El script abre Jugar, mide la entrega con suelo y la cola a cero, y luego registra media de FPS, p95 de tiempo de cuadro, nombre del adaptador y resolución en el mismo encuadre (mínimo de 12 cuadros y 4 s por configuración). Compara las medianas de las tres pasadas. Añade `--render-sweep` después de `--graphics=low` para cambiar solo resolución y sombras dentro de una misma ejecución. Si el equipo respeta V-Sync y llega al límite del monitor, no trates un empate como ausencia de mejora; mira los tiempos de cuadro o repite sin límite.

## Validación sobre `331dd766`

- Importación nueva de Godot; arranque predeterminado verificado con ajustes originales y colisión antes de dar el control.
- Prueba del preset de integrada: guardado y cancelación, escala y sombras aplicadas, tamaños reales de texturas, shader y radio correctos; conducción de 15 m al salir de Pereda y suelo confirmado después de teletransportar a Cañadío y al Sardinero.
- `HardscapeLODSmokeTest`, ocho sondeos de superficie de S-20 y dos vueltas de `ParkingSmokeTest` en El Camello sin fallos. El ensayo de assets dio cinco pruebas correctas y omitió una que requiere GL. El benchmark mostró avisos al cerrar sobre objetos sin liberar; las pruebas de conducción y los resultados de carga finalizaron correctamente. No se verificaron sesiones largas ni todos los tramos a máxima velocidad.
- Sin cambios en `data/`, `assets/`, `pipeline/` ni `game/project.godot` respecto al main con las mallas activas.

## Referencias

- [Guía de gráficos de GTA V para PC de NVIDIA](https://www.nvidia.com/en-us/geforce/news/grand-theft-auto-v-pc-graphics-and-performance-guide/): distancia de detalle y horizonte preservado con varios niveles; controles independientes de sombras y texturas.
- [Pruebas de GTA V de GamersNexus](https://gamersnexus.net/game-bench/1909-gta-v-graphics-optimization-guide): el ajuste limitante cambia con el hardware; el orden de prioridades de una GPU no se traslada a otra.
- [Godot: optimización 3D](https://docs.godotengine.org/en/stable/tutorials/performance/optimizing_3d_performance.html), [escalado 3D](https://docs.godotengine.org/en/stable/tutorials/3d/resolution_scaling.html) y [arquitectura de los renderizadores 4.7](https://docs.godotengine.org/en/4.7/engine%5Fdetails/architecture/internal%5Frendering%5Farchitecture.html): carga por teselas, niveles de detalle, costo de sombras y diferencias de iluminación en Compatibilidad.
- [Sunset Overdrive, GDC](https://gdcvault.com/play/1022268/Streaming-in-Sunset-Overdrive-s) y [Far Cry 5, GDC](https://gdcvault.com/play/1025480/Terrain-Rendering-in-Far-Cry): carga de bloques según avanza el jugador y niveles de detalle de terreno. Referencias de diseño, no implementaciones copiadas.
