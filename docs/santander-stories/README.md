# Santander Stories · manual de producción

El mapa 3D de Santander crece con cada historia. La prueba es sencilla: que alguien de Santander reconozca el sitio y quiera escuchar qué pasó ahí. El aspecto del mapa es estilizado; los sitios, sus detalles y las afirmaciones históricas necesitan referencias.

- **Santander Stories: A pie de calle.** Anécdotas que cuenta la gente de Santander, ligadas a un sitio concreto. Pide permiso antes de usar una voz, un nombre o detalles que identifiquen a quien las cuenta.
- **Santander Stories: Años atrás.** Historias conocidas de la ciudad, documentadas o transmitidas como leyenda. Distinguir hechos, leyenda, ficción literaria y recreación propia.

## Cómo retomar

1. Mira el [estado de los episodios](EPISODIOS.md) y elige un plano que justifique la historia y aproveche el mapa.
2. Usa la [guía de estilo](ESTILO.md) y la [plantilla editable de zoom](zoom/README.md), que conserva los saltos y el ritmo de la prueba de la Grúa de Piedra.
3. Para seguir con el primero, abre el [guion y la lista de planos de Los raqueros](episodios/los-raqueros.md) y las [notas del escenario](../LOS_RAQUEROS.md).
4. Antes de rodar, prepara y revisa el plan con el [manual de rodaje y montaje](RODAJE.md). Para la portada, sigue el [manual de thumbnails](THUMBNAILS.md).
5. Cuando haya un montaje entero, registra su versión y ubicación en el índice. Una captura, una prueba de cámara y un escenario listo no cuentan como vídeo terminado. Añade la fecha y el enlace solo cuando se publique.

## Trabajo por separado

El asistente se ocupa de voz, efectos y montaje. Guzmán puede usar Neon para revisar el repositorio o preparar piezas de Godot (mapa, modelos o animaciones), en una rama o carpeta aparte y con revisión antes de integrarlas. La primera revisión propuesta es de solo lectura: usar Tetuán para decir qué reutiliza del zoom, qué cambia por ubicación y cuál sería la mejora mínima a la grabación. No hace falta montar un editor de cine ni editar el mapa en paralelo.

## Personajes de Los Raqueros

La [base modular aprobada](../../fuentes_assets/santander_stories/raqueros/leeme.md) es la fuente actual para los personajes del rodaje. Incluye cinco cuerpos adultos, niño y niña, tres formas de cabeza, ocho caras unisex con opción de pestañas, manos con cinco dedos, diez peinados y ocho tonos de pelo. El visor permite combinar los presets JSON y exportar un GLB estático en metros.

Para animar, usa el rig y los anclajes de la base. Conserva el [andar aprobado](../../fuentes_assets/santander_stories/raqueros/leeme.md) y usa las [bases de sentarse, levantarse y hablar de pie](../../fuentes_assets/santander_stories/raqueros/animaciones-base.md) cuando encajen: ajusta el asiento, comprueba capas y anima aparte voz, labios y acciones propias de la historia. Los [conjuntos de época aprobados](../../fuentes_assets/santander_stories/raqueros/vestuario-epoca.md) ya están disponibles. La ropa actual se lleva aparte; una lámina de revisión no es un cambio integrado. Para moneda, vestuario del paseo y estado del corte, consulta la [ficha del episodio](episodios/los-raqueros.md).

**No reintegrar el pack anterior.** Los modelos y objetos de prueba bajo `pack_01_raqueros` no se deben importar ni restaurar al integrar `mejora/edificios-santander`. La geometría y los guiones de prueba del pack antiguo no son la referencia para nuevos personajes, ropa o accesorios. Los cambios de edificios y tejados de esa rama son independientes.
