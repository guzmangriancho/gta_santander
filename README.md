# Paquetes reproducibles de los pilotos de autovías

15 de diciembre de 2026. Esta rama solo guarda artefactos: los dos paquetes que
permiten regenerar las mallas de los pilotos de bordes y medianas de autovía.
No contiene código del juego y no forma parte del mapa principal.

El código (generador, pruebas y manuales) vive en `pipeline/interchanges/` y ya
está en `main` y en las ramas `autovias/isla-bordes-piloto` (commit b9818d6) y
`autovias/medianas-piloto` (commit f7ca6cc). Las mallas generadas no están en
ninguna rama de código: se reconstruyen con estos paquetes.

## Contenido

- `gta-santander-bordes-isla.tar.xz` — vista previa de líneas de borde en 102
  piezas de A-67, S-10, S-20 y S-30 (33 cuadrantes). Salida: 33 mallas.
  SHA-256: 570b8036c333c526ea1941d493350e2391d009076b90636f34ea09c7f0e54a52
- `gta-santander-guardarrailes.tar.xz` — tres muestras de defensa visual de
  mediana (A-67 92,59 m, S-20 94,00 m, S-30 85,95 m). Se aplica sobre la salida
  del paquete de bordes. SHA-256:
  2b8cb8c8ab245ed505e43a1e6ec939eca27c7c49d6886ae1beba911cec1b7d77

## Reproducción

1. Descomprime el paquete de bordes y comprueba `sha256sum -c SHA256SUMS`.
2. Con un checkout de `main` (o de `autovias/isla-bordes-piloto`):

   ```bash
   python -m pipeline.interchanges.perimetro --base /ruta/al/checkout \
     --apply /ruta/al/paquete-bordes --output /ruta/salida-bordes
   ```

3. Descomprime el paquete de medianas y aplícalo sobre la salida anterior:

   ```bash
   python -m pipeline.interchanges.perimetro --base /ruta/salida-bordes \
     --apply /ruta/al/paquete-medianas --output /ruta/salida-medianas
   ```

Cada paquete incluye su LEEME con el detalle, el inventario por pieza y los
registros de validación (Python y Godot). Fuente de ortofotos: PNOA, IGN-CNIG
(https://www.ign.es/wms-inspire/pnoa-ma).
