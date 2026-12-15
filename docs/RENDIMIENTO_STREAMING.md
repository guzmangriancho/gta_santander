# Tirones de streaming y menú de pausa

## Cómo usarlo

- **Esc → Gráficos**: distancia de detalle, resolución 3D y sombras se aplican al guardar sin salir de la partida. La escala cambia al momento; los chunks se ajustan al radio nuevo al reanudar. Los cambios de **texturas de biblioteca** y **material del terreno** se guardan para la próxima vez que se cargue el mundo. El menú lo indica para evitar reconstruir mallas o materiales bajo el jugador.
- **Esc → Información de rendimiento** o **H**: apagada al arrancar. Muestra FPS, intervalo real entre cuadros con p50/p95/p99 (hasta 240 muestras), cuadros por encima de 33 ms, física medida por Godot, llamadas de dibujo, primitivas, resolución 3D y renderizador. También muestra teselas activas, candidatas, etapas de montaje, I/O y decoración, y el peor cuadro desde que activaste el panel con su fase de streaming más cara y tesela cuando se conoce. El intervalo se reinicia al reanudar para no contar el tiempo en pausa. Pulsa H dos veces para comenzar una ventana nueva.
- **Memoria**: la memoria del motor y el vídeo son contadores reportados por Godot. El RSS es el uso residente del proceso y se lee por separado en Linux. Un dato no disponible figura como N/D, no como cero. El panel no atribuye todo un cuadro lento al streaming: mide el trabajo del hilo principal de streaming por separado.
- **Cancelar** no aplica ni escribe ajustes. Esc cierra primero la pantalla de gráficos o el mapa grande si está abierto; en pausa, Esc o **Continuar** conservan posición y restauran el modo anterior del ratón.

## Qué se cambió para suavizar la carga

Se limita la cantidad de lecturas de teselas en espera y se da prioridad, dentro del mismo radio, al terreno que el vehículo encontrará antes. El trabajo de separar las caras del asfalto acabado pasa al lector en segundo plano; se reparte la preparación de mallas por tipo y la preparación física por superficie en lugar de hacerlo todo en el mismo cuadro. La decoración manual se prepara aparte tras la geometría, con preferencia por el suelo con colisión para evitar montarla y recolocarla dos veces cuando es posible. Para la colocación se indexan caminos y huellas por celdas, y la decoración de fachadas solo prepara los edificios que tienen reglas manuales. Las mallas, assets, radios del perfil, colisiones de emergencia y mapa base no cambian. El teletransporte puede seguir causando un pico porque el juego debe garantizar suelo antes de mover al jugador.

## Medición de antes y después

Referencia `29ea8b5`, que era la punta de `rendimiento`. Mismo mapa y preset de distancia corta (900 m), texturas 512 px y terreno simplificado en los dos lados. Medición serial, **sin render** ni panel de depuración, en Linux con Godot 4.7 estable (`5b4e0cb0f`), 1 vCPU Intel Xeon 8375C y 1.993 MiB RAM sin swap. Se mueve un foco sintético desde Pereda hacia el oeste, unos 3,46 km en pasos de 5 m, con velocidad de trabajo de 22 m/s para el predictor de teselas. El foco no espera lo que tardaría en recorrer 5 m un coche real: es una prueba acelerada de carga, no una grabación conduciendo, ni un benchmark de la iGPU. Excluye el arranque y mide 693 cuadros por pasada, atravesando 11 teselas. Al final se comprueba que la cola ha llegado a cero. En el recorrido se verifica que, cuando existe una tesela de mapa para la posición, estén montadas sus colisiones antes de seguir el foco.

| Mediana de 3 pasadas por versión | Antes | Después |
|---|---:|---:|
| p50 de intervalo entre cuadros | 6,92 ms | 6,93 ms |
| p95 | 199,77 ms | 100,63 ms |
| p99 | 556,82 ms | 507,57 ms |
| Cuadros >33,33 ms | 97 | 80 |
| Cuadros >50 ms | 82 | 62 |
| Peor cuadro de cada pasada | 1.437,79 ms | 703,41 ms |
| Pico RSS del proceso en la prueba | 1.415,7 MiB | 1.058,7 MiB |

Los peores cuadros por pasada fueron 1.267 a 1.668 ms antes y 690 a 734 ms después. El p95 cae un ~50 %; el número de cuadros >50 ms cae un ~24 %. El p50 no mejora y hubo más cuadros >16,67 ms (111 a 121 en la mediana), porque repartir trabajo puede desplazar parte del coste a cuadros de duración media. Todavía quedan picos, especialmente construcción de colisión de mallas densas, decoración pesada y las cargas urgentes que protegen al coche. Los números no predicen cuántos tirones verá la gráfica integrada. Un ensayo previo con el perfilador asociado a cada cuadro orientó el diagnóstico; las seis pasadas de la tabla usan el perfilador apagado para no medir su propio coste.

## Repetir y comprobar

1. Para probar jugando en tu PC, abre el mismo perfil en ambas revisiones y conduce el mismo recorrido saliendo de Pereda tras esperar a que cargue alrededor. Activa H justo antes de conducir y conserva p95/p99, cuadros >33 ms y la línea de pico/fase/tesela. Para repetir desde cero, apaga y enciende H. Haz varias pasadas con el mismo renderizador y los mismos ajustes.
2. Para reproducir la prueba CPU en esta revisión:

   ```text
   godot --headless --path game --script res://scripts/tests/ChunkStreamingBench.gd
   ```

   Usa el mismo script en la referencia para obtener la comparación. Si lo anexas a una base antigua solo para diagnosticar, no tienes que cambiar mallas ni parámetros. Añade `-- --profile-phases` para identificar qué trabajo coincide con un pico en la revisión que tiene la instrumentación; úsalo para diagnóstico, no para compararlo con la tabla sin muestreo.
3. Validado con Godot: arranque al menú real; Esc, mapa M, Cancelar, Guardar, ajustes inmediatos y diferidos, estado de depuración y restauración del ratón, con render software y sin render. Tras reanudar, el coche vuelve a responder y el rayo detecta el suelo. Se comprobó coincidencia exacta de las matrices de malla (vértices, normales, colores e índices) entre carga síncrona y por etapas para 19 superficies de tres teselas y 14.020 caras de fachada que conservan sus datos al filtrar. Sin fallos en los ocho sondeos S-20, los dos tramos de El Camello, la transición de detalle del firme o el ensayo de fachadas automáticas; el ensayo aislado de assets con GL pasó las seis pruebas, incluida la recarga. El entorno de una CPU mostró el aviso conocido de trabajos de Jolt sin impedir terminar esas pruebas.
