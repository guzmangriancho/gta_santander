# Puente de la avenida de Severo Ochoa (Santander)

Los dos sentidos del puente ocupan `c_18_08` y `c_18_09` y cruzan la junta `z=1440`. En planta corresponden a OSM `70984686` (un carril de coches hacia el norte) y `130013969` (dos hacia el sur). Al este, el carril bici bidireccional está cartografiado por separado, `846937689`, `846937696`, `846937695`, con dos metros de ancho y una acera exterior independiente. Al oeste hay una acera sin carril bici. Es un puente distinto del atirantado de `c_17_10`.

Se sustituyen las caras de terreno vial GTAR/GTAP que interferían con el tablero, las aceras y el carril bici, no se cubren con una malla paralela. La acera exterior este continúa unos 147 m desde el estribo norte hasta el pavimento existente antes del paso de cebra. En el sur, la guía ciclista llega hasta el cruce con la calle Rafael Elola Torcida y la acera pierde altura en una rampa corta hacia su rellano. Los pasos existentes y las calles laterales mantienen sus geometrías fuera del recorte. Se ajusta la rasante del tablero y de sus splines, sin cambiar IDs ni giros de IA. Alturas, acabados, defensas, mediana y mobiliario son aproximaciones del juego.

## Reproducción

Desde la raíz, con el mundo original anterior a este arreglo y un destino independiente:

```sh
python pipeline/bridges/puente_severo_ochoa.py \
  --source data/processed/world/chunks --output /tmp/severo/chunks \
  --qa-dir /tmp/severo/qa
```

No ejecutar sobre el resultado propio. El destino recibe ocho archivos de intercambio, no un mundo completo. Para repetir la prueba, copiar o enlazar el resto del mundo en un directorio de pruebas, instalar esos ocho archivos en copias de ambos chunks y apuntar `TEST_WORLD` a ese directorio. En Godot, usar `--headless --path game --fixed-fps 60 --script` con estos scripts (ruta absoluta) de `pipeline/tests/road_rim/`:

- `severo_drive.gd`, con `DRIVE_ROUTE` apuntando a `severo-drive-all.json`.
- `severo_walk.gd`, con `PEDESTRIAN_ROUTES` apuntando a `severo-travel-walk.json`.
- `severo_cycle_rays.gd`, con `CYCLE_RAYS` apuntando a `severo-cycle-rays.json`.

## Verificación y límites

Cada uno de los tres carriles de coche se recorrió en ambos sentidos, 146/146, hasta 18 m y 35 m dentro de las vías de enlace reales en el sur y norte, respectivamente. Mínimo de dos a cuatro ruedas en apoyo según la ruta. Las aceras se recorrieron en los dos sentidos, 261/261 al este y 162/162 al oeste. El carril bici se recorrió a pie en los dos sentidos (243/243) y se verificó con 725 rayos en cada uno de tres perfiles, centro y ambos bordes a 0,94 m del eje. Los últimos puntos del norte corresponden al pavimento GTAP existente en el rellano. No se ensayaron una bicicleta conducible, todos los giros en los cruces vecinos ni el gálibo de vehículos altos.

Referencias: [ortofoto PNOA](https://www.ign.es/wms-inspire/pnoa-ma), IGN/CNIG, CC BY 4.0; [OSM, carril bici sobre el puente](https://www.openstreetmap.org/way/846937696). Vistas de calle de agosto de 2026 al norte y septiembre de 2022 al sur, consultadas para distinguir pavimentos y confirmar los accesos. No se copiaron imágenes de Google al juego.
