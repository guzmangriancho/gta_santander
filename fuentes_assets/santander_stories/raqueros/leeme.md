# Bases editables de los raqueros

Fuente para los personajes de Santander Stories. Abre `visor-raqueros.html` en el navegador; funciona sin conexión. Descarga y descomprime `presets-raqueros.zip` para abrir cualquiera de los presets con «Abrir JSON». `catalogo-raqueros.json` contiene esos mismos presets por categoría y se puede consultar sin descomprimir nada. Al editar, guarda tu propia copia con «Descargar JSON».

| Categoría | Campos de `forma` |
|---|---|
| Cuerpos | `varianteCuerpo`: `base`, `delgada`, `robusta`, `mujer-recta`, `mujer-amplia`, `nino`, `nina`. La altura está en metros. |
| Cabezas | `varianteCabeza`: `redonda`, `angular`, `ovalada`. En niño y niña, omítelo para conservar la forma infantil propia. |
| Cara | `rostro`: del 17 al 24, unisex. `0` quita los rasgos. `pestanas`: 0, 2 o 3 por ojo. Los presets con pestañas usan 2. |
| Manos | `curvaDedos`: de 0 (abierta) a 1 (cerrada). `flexionDedos`: cinco valores, del pulgar al meñique, para una pose personalizada. Se aplica a las dos manos. |
| Peinados | `pelo`: `corto`, `raya`, `rizos`, `quiff`, `bob`, `mono`, `trenza`, `ondas`, `mullet`, `liso`. Omítelo para quitar el pelo. |
| Tonos | `tonoPelo`: `negro`, `moreno`, `castano`, `rubio-oscuro`, `rubio-dorado`, `cobrizo`, `entrecano`, `plata`. Se aplica al peinado elegido; los presets de color muestran el 8. |

Parte de un JSON de cuerpo y combina los campos de los demás módulos. Si copias un preset entero de cara, pelo o tono, también copiarás el cuerpo de la muestra; para cambiar solo el módulo, copia solo sus campos de `forma`. No borres `version`, `tipo`, `nombre`, `id` ni `arcilla` del JSON base. Usa un `id` propio en minúsculas, sin tildes ni espacios.

## Exportación para rodaje

El visor exporta un GLB estático en metros, con piezas separadas y sin esqueleto ni clips de animación. El original que se edita y guarda es el JSON. Las poses de dedos sirven de prueba. El azul se reserva para controles técnicos; los conjuntos de ropa llevan tonos de piel naturales. El pack anterior de prueba no es fuente para nuevos personajes ni accesorios; la moneda queda pendiente de rehacer. No afecta al monumento ni al guion del episodio.

El visor lleva Three.js; consulta `licencia-three.txt`.

## Ropa, piel y andar

- `forma.ropa` combina `superior` (`camiseta` o `sudadera`), `chaqueta` (`pana` o `gabardina`), `pantalon` (`chinos` o `corto`), `calzado` (`playeras` o `botas`), `gorro` (`gorro` o `gorra`), `gafas` (verdadero o falso) y `paleta` (1–4). Los cinco conjuntos de referencia conservan el ajuste aprobado.
- `forma.tonoPiel` contiene uno de ocho materiales. Puedes combinarlo con cualquier cuerpo, cara o peinado.
- `raquero-andar.glb` es el personaje de prueba con el clip local **Andar** (1,04 s, 16 articulaciones de piezas rígidas). Activa el bucle de animación en el motor; el archivo no desplaza la raíz. Para el paso mostrado, aplica aproximadamente 0,95 m/s de avance. `andar-muestras.json` conserva 53 muestras editables en espacio del modelo, con el mismo primer y último estado.
- Para reproducir directamente en el navegador: `visor-raqueros.html?estudio&andar&cuerpo=base&variante=ovalada&altura=1.79&rostro=19&pelo=raya&tonoPelo=moreno&tonoPiel=beige&ropa=%7B%22superior%22%3A%22camiseta%22%2C%22pantalon%22%3A%22chinos%22%2C%22calzado%22%3A%22playeras%22%7D`. El clip se probó con ese conjunto, no con todo el armario ni en una escena del juego. Sentarse y hablar quedan pendientes.
