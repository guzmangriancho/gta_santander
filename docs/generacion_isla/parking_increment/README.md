# Aparcamiento automatizado: 225 plazas adicionales verificadas

Paquete local sobre `162c1cc7bfe381f00662b6916d5c9858edfa5b37`. Siete GTAR en la ruta que carga el mapa. No cambia el índice, el cargador, el grafo ni la conducción.

| Ubicación (vía OSM) | Plazas nuevas | Intervención |
|---|---:|---|
| San Roque, fila norte (679675477) | 38 | Bolsillo generado, acera continua mínima 7,90 m |
| Santa María Micaela (1382813467) | 9 | Misma regla, acera mínima 2,01 m; no incluye las 13 del piloto manual |
| Recinto 365957972 | 3 | Pintura en firme existente |
| Hospital de Liencres, recinto 453081163 | 5 | Pintura en firme existente |
| Recinto 65474720 | 4 | Pintura en firme existente |
| Recinto 66334290 | 166 | Pintura en firme existente, dos teselas |
| **Total** | **225** | **6 ubicaciones; 7 teselas** |

Sobre las 1.000 plazas nuevas en 23 recintos del lote anterior: 1.225 distribuidas en 29 ubicaciones entre los dos lotes, sin contar las tres de partida. No es un censo de las plazas reales. El lazo, las bolsas de Gerardo Diego, Los Castros y los demás candidatos no probados no forman parte del paquete. Sin azul, amarillo ni ZBE.

## Reproducir y comprobar

Desde la raíz de este código, contra una copia de `162c1cc`, con las dependencias de Python del pipeline instaladas, sin tocar su mapa:

```sh
python -m pipeline.marcas.approved_parking --base /ruta/al/base \
  --manifest docs/generacion_isla/parking_increment/approved.json \
  --out /ruta/nueva/fuera/del/base
```

Omitir `--out` para inventariar estados sin escribir. Solo los registros `approved` materializan mallas. El manifiesto fija los SHA-256 base y final. Las dos filas se regeneran desde la evidencia geométrica medida y registran accesos, pasos, verificaciones de soldadura y recorrido; los cuatro recintos se reproducen reaplicando los triángulos aprobados de pintura guardados en `approved_faces/`, con su geometría de entrada y sus fuentes en `evidence/`. Las GTAR resultantes deben coincidir byte por byte. Las líneas y señales previas se conservan como prefijo exacto de la sección de detalles. En los cuatro recintos no cambia ningún grupo de firme o acera; en las dos calles el grupo principal se conserva y se actualiza solo el firme secundario y el borde de acera local.

Para reproducir el QA en una copia con las mallas finales, copiar las tres especificaciones `sanroque-drive.json`, `micaela-drive.json` y `parking-routes.json` a `data/processed/world/interchange_tests/` de esa copia. Ejecutar Godot `--headless --path game --disable-render-loop --fixed-fps 60 --script <ruta-absoluta-a-evidence/parking-drive.gd> -- <nombre-sin-.json>` para cada una; `loader.gd` se ejecuta con la ruta absoluta de `loader-fixture.json`. No se modifica el controlador para ninguna prueba.

Resultado sobre las siete teselas a la vez: cargador 7/7; San Roque 185/185 y 223/223; Micaela 67/67 y 63/63; regresión del acceso base 97/97. Las cuatro rutas de calle mantuvieron cuatro ruedas apoyadas. Los cuatro recintos agregan únicamente pintura y se inspeccionaron antes con las mismas mallas; no se confunde la regresión de conducción con un recorrido de cada plaza. Las vistas de las dos calles se volvieron a inspeccionar tras partir los fragmentos del bordillo viejo en los extremos del recorte. Registros adjuntos en `evidence/`.

Fuentes: [© colaboradores de OpenStreetMap, ODbL](https://www.openstreetmap.org/copyright), extractos y claves en `evidence/osm-sources.json`. Ortofotos IGN/PNOA: `evidence/*-pnoa-url.txt`. Base de las superficies: mallas y grafo del juego. No publicar sin revisión del historial y la rama de destino.
