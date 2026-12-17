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

El visor exporta un GLB estático en metros, con piezas separadas y sin esqueleto ni clips de animación. El original que se edita y guarda es el JSON. Las poses de dedos sirven de prueba; el rig, la animación, la ropa y la importación en escena son pasos posteriores. Las muestras conservan la piel azul de estudio. El pack anterior de prueba no es fuente para nuevos personajes ni accesorios; la moneda queda pendiente de rehacer. No afecta al monumento ni al guion del episodio.

El visor lleva Three.js; consulta `licencia-three.txt`.
