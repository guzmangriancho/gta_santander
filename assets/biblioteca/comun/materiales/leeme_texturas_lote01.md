# Santander: texturas sin juntas · Lote 01

Seis materiales base generados por procedimiento. No son escaneos ni reproducen una calle concreta. Cada material incluye dos PNG RGB de 1024 × 1024 píxeles: `_albedo` (color base, sRGB) y `_normal` (normales en espacio tangente, datos lineales, convención OpenGL +Y). Si el importador espera −Y, invierte solo el canal verde. Empieza con rugosidad alta y metalicidad 0 como valores del material: no se incluyen mapas de rugosidad, altura ni oclusión.

| Archivo base | Uso | Cobertura de una repetición UV |
| --- | --- | --- |
| `tex_revoco` | Fachadas enlucidas y pintadas | 3 × 3 m |
| `tex_ladrillo` | Ladrillo visto a soga | 2 × 2 m; módulo con junta: 25 × 6,25 cm |
| `tex_piedra` | Mampostería en hiladas, zócalos y muros | 2 × 2 m |
| `tex_baldosa` | Aceras y plazas | 2 × 2 m; módulo con junta: 50 × 50 cm |
| `tex_adoquin` | Pavimento de adoquines trabados | 2 × 2 m; módulo con junta: 12,5 × 12,5 cm |
| `tex_asfalto` | Calzadas sin pintura vial | 4 × 4 m |

## Importación y rendimiento

- Usa muestreo Repeat en U y V, mipmaps y, en el suelo, filtrado anisotrópico si lo admite el motor. Usa UV en metros o divide la distancia en metros por la cobertura indicada; alinea las hiladas con la fachada. El mosaico muestra 3 × 3 repeticiones de color base por material; los recuadros no comparten escala física.
- El PNG es el original de trabajo, no el formato de GPU. Comprime en la importación con un formato compatible con el destino. Por ejemplo, BC7 para color y BC5 para normales donde estén soportados; para web, valora KTX2/Basis si el cargador admite la transcodificación y la calidad se mantiene.
- Compara 512 y 1024 px en la misma calle y con la cámara del juego. Para superficies lejanas, prueba 512 px o deja solo el color base en un material simplificado. Mide memoria y tiempo por fotograma en el equipo objetivo antes de aplicarlo a todo el mapa.
- Comparte material y texturas entre fachadas o tramos. Varía el tinte por instancia cuando el motor lo permita sin perder agrupación; no dupliques los PNG por edificio. En paredes largas, se puede notar el patrón del ladrillo o de la piedra; en calzadas amplias, el moteado del asfalto. Rompe la repetición con cambios por tramo o suciedad puntual, sin girar las hiladas ni mezclar escalas de ladrillo.
- Mantén marcas viales, parches y pasos de peatones aparte. No se ha instalado ni probado este lote en el motor del juego.
