# Guia Espacial para Agente de Assets / Street View

Este directorio (`docs_agente_assets/`) se regenera automaticamente con `python pipeline/export_agent_guide.py` y **nunca modifica `assets/biblioteca/`**.

## Totales indexados en la isla

- Chunks con geometria urbana: **349**
- Edificios del Catastro: **13846**
- Caras de fachada estables (`edif_*_<card>_<hash>`): **471649** (3553 con POI comercial asignado)
- Plazas peatonales (`plaza_*`): **1297**
- Tramos/paseos peatonales (`acera_*`): **9251**
- Biblioteca enlazada: **361** modelos GLB, **9** carpetas de texturas, **8** materiales, **1** conjuntos de referencia

## Coordenadas, sincronizacion e IDs estables

- **Sistema de ejes:** `1 unidad = 1 m`, `+X` = Este, `-Z` = Norte, `+Y` = arriba.
- **Caras (`edif_<ref_catastro>_<cardinal>_<fnv1a8>`):** derivadas unicamente de referencia catastral, centroide de cara, alto, ancho y acimut (no cambian al reordenar vertices ni regenerar chunks).
- **Plazas (`plaza_<osm>_<fnv1a6>`) y Aceras (`acera_<osm>_<fnv1a6>`):** basadas en `osm_id` + centroide/area/longitud geometrica.
- **Estado limpio:** `assets/mapa/zonas/` se entrega vacio para poblar modularmente por subzonas.
- **Sincronizacion hacia `game/`:** SOLO necesaria para exportar/empaquetar: `python pipeline/sync_game_assets.py --mode export`. En el editor NO hace falta: el juego lee `assets/` directamente del repo (pull-and-play); un `game/assets_runtime/` viejo y desactualizado ya no se usa en el editor.
- **Validacion aislada:** abrir `game/scenes/tests/AssetPipelineTest.tscn` para probar barandilla en pendiente, cenefa en U, ventana en centro inferior del vano, `F5` y `F6`/`K` sin tocar `assets/mapa/zonas/`.
- **Inspeccion en mapa completo:** Pulsa `F6` para apuntar a cualquier fachada/plaza/acera en `WorldRoot.tscn` y `K` para copiar el snippet JSON listo para pegar en `assets/mapa/zonas/`. Pulsa `F5` para recargar al instante sin duplicados.

## Estructura de `assets/mapa/zonas/<zona>/<subzona>/`

- `zona.json`: metadata opcional (`nombre`, `activa`).
- `objetos.json`: array/objeto `items` con `{id, asset_id, pos_xz, y_offset, rot_deg, scale, snap_to_ground}`.
- `tramos.json`: array/objeto `items` con `{id, tipo|conjunto, puntos_xz, y_offset, snap_to_ground, pretil}`.
- `fachadas.json`: array/objeto `items` con `{face_id, material, pisos_material, ventanas, contraventanas, balcón, balcon_cada_pisos, planta_baja: {tipo, puerta_id, rotulo}, zocalo_material}`.
- `superficies.json`: array/objeto `items` con `{id, tipo, surface_id|walkway_id|poligono_xz, franja_puntos_xz, material, textura_id, ancho_m, uv_offset, uv_scale, y_offset}`.
- `areas.json`: array/objeto `items` con `{id, poligono_xz, assets, densidad_por_100m2, semilla, evitar_calzadas, evitar_edificios, escala_rango}`.

## Zonas de arranque rapido

- [Sardinero · Paseo de El Camello y Reina Victoria](zonas/sardinero_el_camello.md)
- [El Sardinero · Jardines de Piquio y Plaza de Italia](zonas/sardinero_piquio.md)
- [Centro · Paseo de Pereda, Canadio e Isabel II](zonas/centro_pereda_canadio.md)
