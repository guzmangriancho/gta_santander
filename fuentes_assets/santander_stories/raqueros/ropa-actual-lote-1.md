# GTA Santander · Vestuario actual, lote 1

[Descargar las fuentes editables y los 16 modelos GLB](ropa-actual-lote-1.zip).

| Prenda | Tonos |
| --- | --- |
| Vaquero recto algo holgado | Índigo, azul medio, lavado, grafito |
| Chubasquero corto con capucha | Marino, oliva, mostaza, pizarra |
| Sudadera lisa de cuello redondo | Gris, granate, azulete, jade |
| Cárdigan de punto sobre camiseta | Avena, bosque, carbón, rosa viejo |

El paquete contiene las mallas, el catálogo de cuerpos y las 16 muestras exportadas. Los cortes y colores coinciden con los de la primera lámina. No cambia los peatones del juego, el mapa ni el vestuario de época.

## Abrirlo en Godot

- Importa un GLB de `actual/export/`. Los modelos son personajes vestidos completos, con piezas rígidas articuladas y cuatro clips: `sentarse` (2,62 s), `sentado` (4,16 s), `levantarse` (2,45 s) y `hablar` (7,10 s, sin animación facial). No sobrescriben el andar existente.
- Usa el banco de referencia del modelo: `asientos.json` indica altura (`top`), borde delantero (`front`), fondo (`back`) y ancho (`width`), en metros. Suelo Y=0, frente +Z. Un asiento de otra altura o con respaldo necesita una revisión aparte.
- Al importar se conserva el color base. Si Godot 4.7 no activa el detalle de `COLOR_0`, llama a `colores-godot.gd` con `aplicar(actor)`; activa el color de vértice sin reemplazar los materiales del resto de la escena.

## Rehacer y comprobar

Desde `actual/`, con Python 3 y Node:

```sh
python build.py
npm ci
node exportar.mjs
node comprobar.mjs
godot --headless --path . --script comprobar-godot.gd
```

`node exportar.mjs 2 raquero-mujer-recta marino lavado` genera, por ejemplo, el chubasquero marino con vaquero lavado sobre esa base. Los números 0–7 corresponden a los ocho conjuntos de referencia. El cuarto argumento cambia solo el lavado. `node exportar.mjs` sin argumentos genera las 16 muestras. Consulta `modelos.mjs` para los cuerpos y colores disponibles.

Validación: 112 combinaciones de prenda, color y cuerpo (siete bases), 23.772 muestras de sentarse, mantenerse sentado y levantarse. Se comprobó el apoyo y un contacto con el banco a menos de 3 mm en reposo. Los 16 GLB pasaron el validador glTF y se importaron y reprodujeron en Godot 4.7. Los ocho conjuntos de referencia se revisaron visualmente en el banco; la prueba no cubre la aparición de peatones en el mapa.
