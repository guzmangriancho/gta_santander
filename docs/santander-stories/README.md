# Santander Stories · manual de producción

El mapa 3D de Santander crece con cada historia. La prueba es sencilla: que alguien de Santander reconozca el sitio y quiera escuchar qué pasó ahí. El aspecto del mapa es estilizado; los sitios, sus detalles y las afirmaciones históricas necesitan referencias.

- **Santander Stories: A pie de calle.** Anécdotas que cuenta la gente de Santander, ligadas a un sitio concreto. Pide permiso antes de usar una voz, un nombre o detalles que identifiquen a quien las cuenta.
- **Santander Stories: Años atrás.** Historias conocidas de la ciudad, documentadas o transmitidas como leyenda. Distinguir hechos, leyenda, ficción literaria y recreación propia.

## Cómo retomar

1. Mira el [estado de los episodios](EPISODIOS.md) y elige un plano que justifique la historia y aproveche el mapa.
2. Usa la [guía de estilo](ESTILO.md) y la [plantilla editable de zoom](zoom/README.md), que conserva los saltos y el ritmo de la prueba de la Grúa de Piedra.
3. Para seguir con el primero, abre el [guion y la lista de planos de Los raqueros](episodios/los-raqueros.md) y las [notas del escenario](../LOS_RAQUEROS.md).
4. Cuando haya un montaje entero, registra su versión y ubicación en el índice. Una captura, una prueba de cámara y un escenario listo no cuentan como vídeo terminado. Añade la fecha y el enlace solo cuando se publique.

## Trabajo por separado

El asistente se ocupa de voz, efectos y montaje. Guzmán puede usar Neon para revisar el repositorio o preparar piezas de Godot (mapa, modelos o animaciones), en una rama o carpeta aparte y con revisión antes de integrarlas. La primera revisión propuesta es de solo lectura: usar Tetuán para decir qué reutiliza del zoom, qué cambia por ubicación y cuál sería la mejora mínima a la grabación. No hace falta montar un editor de cine ni editar el mapa en paralelo.

Propuesta de siguiente activo, no encargo iniciado: **un modelo de raquero con esqueleto editable en Godot**. Un chaval con ropa de época basada en referencias, en el estilo del mapa. Basta una prueba de pose para ver que el esqueleto permite esperar al borde, inclinarse y volver a estirarse. No encargar un salto cerrado: el salto, el gesto de sacar la moneda y la coincidencia con la estatua se animan para cada plano. Pedir variantes solo si el personaje aguanta el encuadre y el esqueleto se puede reutilizar. Después, peatones para el paseo actual. Un barco como la Regina solo cuando un plano lo necesite. Medir el rendimiento en el recorrido real bahía–muelle antes de pedir optimizaciones.

Encargo que Guzmán se plantea para Neon, aún sin entrega: personas infantiles y adultas por capas, con ropa, pelo y gorros intercambiables. La propuesta técnica es partir de dos bases con proporciones propias y la misma estructura y nombres de huesos. Guardar el archivo editable, más una exportación probada en Godot. Probar posturas de pie, sentado y antes del salto, y revisar el ajuste de la ropa al doblar brazos y piernas. No pedir animaciones finales: quedan para el rodaje.
