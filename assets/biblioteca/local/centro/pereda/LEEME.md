# Jardines de Pereda y Centro Botín

Recreación exterior para GTA Santander. Centro Botín está modelado desde cero, con dos envolventes curvas distintas, un patrón cerámico propio, fachadas acristaladas, pilotis, escaleras y pasarelas, terraza y lucernario. Las dimensiones se interpretaron a partir de los planos y la ortofoto. No incluye salas, exposiciones ni interiores visitables. Las esculturas y el mobiliario son aproximaciones, no escaneos.

Los Jardines incluyen trazados de caminos y parterres, pavimento azulado, arbolado, estanque y puente, templete, monumento a Pereda, tiovivo, zona de juegos, fuentes y anfiteatro. El muelle se ajusta a la costa que se ve en la ortofoto. El cambio a las mallas de terreno y paseo se limita a `c_28_11` y `c_29_11`; no cambia la geometría de carreteras. Se retiran dos volúmenes provisionales que quedaban dentro del Centro y del templete.

## Vegetación reutilizable

Las colocaciones se definen en `assets/mapa/zonas/centro/pereda/objetos.json` y apuntan a IDs del catálogo maestro. Para las copas anchas se usa `maple` y para las altas, `linden` (ambos en `biblioteca/comun/modelos/paseo/`); las palmeras usan `palmera_piquio` (`biblioteca/comun/modelos/paisaje/`). Conservan sus posiciones, orientación y una altura aproximada a la anterior mediante la escala de cada colocación. Las demás especies ya usan el catálogo común. En esta carpeta quedan las piezas exclusivas del Jardín y del Centro Botín, no copias de árboles ni palmeras.

## Instalar

Desde la raíz del repositorio (base de prueba `c421318`):

```sh
git apply --check pereda_y_centro_botin.patch.txt
git apply pereda_y_centro_botin.patch.txt
```

Usa el nombre exacto con el que descargues el archivo. Reinicia el juego: F5 por sí solo no carga los nuevos modelos, las mallas y el código. La zona se autodetecta; no modifica `assets/mapa/indice_zonas.json`. Si usas una copia exportada de `game/assets_runtime/`, vuelve a sincronizarla con `python pipeline/sync_game_assets.py`. Posición de referencia en coordenadas del juego: acceso al Centro desde los jardines, X=-236, Z=129.

## Referencias

- Centro Botín / Renzo Piano Building Workshop: [planos y alzados](https://www.centrobotin.org/en/galeria/drawings-and-sketches/) y [fotografías](https://www.centrobotin.org/en/galeria/building-images/).
- Centro Botín: [Jardines de Pereda](https://www.centrobotin.org/obra-carta/jardines-de-pereda/), especies, pavimento y fotos.
- Pamela Cahill: [fotos del parque y del templete](https://pamelacahill.com/2014/08/25/santander-pereda-gardens-by-botin-centre/).
- PlayOffice: [planta y fotografías del parque infantil](https://playoffice.es/espacios_exteriores/playground-centro-botin-2/).
- Geometrías de referencia: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL; [PNOA Máxima Actualidad](https://www.ign.es/wms-inspire/pnoa-ma?service=WMS&request=GetCapabilities), IGN / SCNE, CC BY 4.0; Dirección General del Catastro, Ministerio de Hacienda.

Las fotografías se usaron como referencia y no se incluyen en los modelos. Las texturas de esta ampliación se han creado para el juego.

## Texturas recuperadas

Los PNG en `texturas/` coinciden con la exportación actual de los tres GLB visuales. No existe un generador de su geometría en el repo. Si cambias un PNG, usa la ruta de reempaquetado y la comprobación descritas en `docs/MATERIALES_SANTANDER.md`; evita reexportar la malla desde otra herramienta solo para cambiar una imagen.
