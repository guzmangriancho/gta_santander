# Prueba local: parking del campus en Avenida de los Castros (prototipo)

Candidato local acotado a las teselas `c_28_13` y `c_29_13`, hijo directo de `162c1cc` (main publicado). Recinto [OSM 58646020](https://www.openstreetmap.org/way/58646020), 2.280 m² de firme ya horneado, sobre su acceso nativo de sentido único [OSM 26569714](https://www.openstreetmap.org/way/26569714). La pasada general no lo detectaba porque medía trozos sueltos (0,94 m y 1,11 m) frente al umbral de 2,5 m; `gates_stitch.py` une trozos consecutivos de la misma vía y sentido.

Resultado: el trazado perimetral daba 42 plazas, pero 32 ocupaban pasillos reales del grafo nativo, así que se descartaron y quedan 10. Es pintura nueva sobre firme existente; no se añadió acceso, ni se movieron pasos, carriles ni terreno. No reproduce una distribución oficial del campus; la Universidad publica su inventario real en https://web.unican.es/descubre-tu-campus/Paginas/Aparcar-en-la-UC.aspx .

Verificación (registros en este directorio): 1.038 comprobaciones de apoyo en vértices, las 2 mallas tocadas cargan en Godot (2/2), 5 rayos del recinto más sondas de base, y conducción de entrada por la vía nativa 43/43 puntos con cuatro ruedas apoyadas. Dos capturas inspeccionadas, más ortofoto IGN/PNOA del recinto (`pnoa-url.txt`).

Estado: PROTOTIPO. Los scripts conservan rutas de trabajo absolutas del entorno de prueba; antes de cualquier integración hay que convertir el reintento en una opción del generador (`--retry-native-gates-of`), sin monkeypatch, y repetir la verificación. No publicar.
