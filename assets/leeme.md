# Assets del juego · Santander

Modelos, texturas y materiales preparados el 11 de diciembre de 2026. Todo lo editable va en Git; las cachés y exportaciones regenerables no son la fuente. El código del juego (`game/`) no se toca desde aquí.

## Estructura

```
assets/
  biblioteca/
    comun/                  Piezas genéricas reutilizables
      modelos/<familia>/    Kit Santander v4: 228 GLB por familia
      texturas/             Lote 01: fachadas/ y suelos/, una carpeta por textura
      materiales/           Definiciones JSON de las texturas base
      catalogo_kit_v4.*     Catálogo del kit (rutas ya actualizadas)
      leeme_kit_v4.md
    local/                  Diseños reconocibles de un sitio concreto
      sardinero/el_camello/ Banco, barandilla (piezas + conjunto) y cenefa
      sardinero/piquio/     Banco azul de Piquío
      centro/isabel_ii/     Acera de rombos (texturas + material)
      centro/rubio_gravina/ Franja de color (texturas + material)
      costa_quebrada/       127 detalles para Liencres, Mortera, Bezana y Soto
    catalogo/indice.json    ID estable -> ruta, de todos los recursos
  mapa/
    zonas/                  Colocaciones por zona (aún vacío; ver leeme)
fuentes_assets/             Fuentes y alternativas: no los carga el juego
```

## Reglas

- Cada asset se guarda una sola vez. Si una pieza local se usa en otro barrio, se apunta al mismo ID desde allí.
- IDs de recursos, colocaciones y superficies estables aunque cambie un nombre o se mueva un archivo; `biblioteca/catalogo/indice.json` guarda la correspondencia.
- Nombres en minúsculas, sin tildes ni espacios.
- Una carpeta por textura (`color` y `normal`; otras capas solo si se usan). El material enlaza las imágenes y define los metros por repetición.
- Los GLB son glTF 2.0 independientes, en metros, Y arriba. Importa solo las piezas que necesites.

## Qué se incluye

- **Kit Santander v4** (230 piezas): 228 en `comun/modelos/` y los dos bancos locales en `local/`. Conserva sus IDs y su catálogo. No incluye coches, furgonetas, remolques, carritos ni piezas móviles del aeropuerto; las 29 piezas retiradas de v3 (escalinata, fachadas con retales, terraza) no se restauran.
- **Costa Quebrada v2** (127 piezas): edición corregida que sustituye al lote de 180. Sin edificios, monumentos, árboles, grandes rocas, vehículos ni escaleras de altura fija.
- **Barandilla de El Camello**: poste, vano doble (6,72 m), vano simple (4,48 m), pretil opcional y conjunto de ejemplo de dos vanos. Versiones OBJ/MTL en `fuentes_assets/modelos/`.
- **Cenefa de El Camello** (`camello_cenefa`): redibujo corregido del motivo de curvas; reemplaza a `sardinero_ola` del lote de aceras, que no se incluye.
- **Aceras locales**: `isabel_ii_rombos` y `rubio_franja_color`.
- **Texturas base Lote 01**: revoco, ladrillo, piedra, baldosa, adoquín y asfalto (1024 px, color + normal).

## Excluido a propósito

- **Pista multideportiva de Mortera**: era solo una prueba; no forma parte de la biblioteca.
- `sardinero_ola` (sustituida por la cenefa corregida) y los duplicados de lotes anteriores.

## Avisos

- Nada de esto se ha importado ni probado aún en el motor: comprueba escala y orientación con un banco y una farola antes de colocar muchas copias.
- Las medidas son proporciones de trabajo estimadas, no levantamientos.
- Normales en espacio tangente, convención OpenGL +Y: si el importador espera −Y, invierte el canal verde.
- Fuentes y licencias de cada lote, en sus `leeme` / `fuentes` y en `fuentes_assets/referencias/`.
