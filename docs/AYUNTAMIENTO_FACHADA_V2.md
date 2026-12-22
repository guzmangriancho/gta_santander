# Ayuntamiento de Santander, revisión de la fachada de la plaza

Propuesta de asset reutilizable para Semana Grande (EP26) y Mercado de la Esperanza. Generado como geometría y materiales propios; no lleva fotografías en la textura. Conserva el origen, las coordenadas Catastro, el tamaño del cuerpo y el ID de biblioteca del modelo anterior. `ancla-balcon.json` da la posición local del piso y borde del balcón central. No incluye figurantes, fuegos, confeti ni cambios en el terreno.

## Usar y regenerar

- El catálogo registra `ayuntamiento_fachada_v2`. Úsalo como modelo de rodaje separado, en el mismo origen del Ayuntamiento, X/Z `[-716.0, -38.0]`, sin giro ni desplazamiento vertical. El ancla está en [`game/landmarks/ayuntamiento/ancla-balcon-v2.json`](../game/landmarks/ayuntamiento/ancla-balcon-v2.json).
- La ubicación jugable mantiene su modelo y su colisión anteriores. No cambies el ID de la zona hasta comprobar el acceso y la colisión de los balcones en juego; la colisión antigua no certifica la nueva geometría.
- Regeneración en una carpeta aparte: `python pipeline/landmarks/ayuntamiento_v2.py --out /ruta/prueba`. Requiere NumPy, Pillow y Shapely ≥ 2.1. No modifica las mallas de la ciudad.

## Referencias visuales

- https://commons.wikimedia.org/wiki/File:Santander.Ayuntamiento.jpg (foto de fachada; ritmo de huecos, relieve, coronación y balcones).
- https://yourtourguide.es/cantabria/santander/santander-casa-consistorial (contexto e identificación; muestra una versión de la misma vista).
- https://www.santander.es/content/alcaldesa-abre-semana-grande-2023-chupinazo-multitudinario (balcón y público durante las fiestas, solo referencia de puesta en escena).

Se han rehecho las tres plantas de la fachada principal, el arco central rebajado, el balcón pétreo, los dos óculos, las ventanas recesadas, los frisos, la balaustrada, el reloj y el remate. La decoración pequeña se simplifica para el estilo del juego. Costados y patio no tienen un nuevo levantamiento.
