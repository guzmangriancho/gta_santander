# Santander Stories · Pack 01 de Personajes y Objetos (Los Raqueros)

Primer pack reutilizable de personajes estilizados por capas y objetos independientes para rodar en el mapa de Godot sin controlador jugable ni actuación final cerrada, siguiendo la guía de [estilo de producción](ESTILO.md) y el guion de [Los raqueros](episodios/los-raqueros.md).

## Base activa: Taller Muergo

El plato `game/santander_stories/pack_01_raqueros/escenas_prueba/PlatoPruebaPack01.tscn`
muestra las tres variantes del Taller en reposo: Redondo, Alargado y Cuadrado.
Ábrelo en Godot 4.7 y pulsa F6. Las tres escenas reutilizables `Muergo*.tscn`
están en `personajes/`. La moneda, el papel y la piedra siguen siendo objetos
independientes. No se cambia el jugador, el mapa ni el arranque del juego.

### Retocar un modelo

1. Abre `fuentes_assets/santander_stories/pack_01_raqueros/Visor-Muergo.html`
   en el navegador. Abre el JSON de la variante que quieras retocar.
2. Cambia el JSON o pásalo a Gemini y pega el resultado en el visor. Pulsa **Ver cambios**.
3. Guarda el JSON actualizado y exporta el GLB con **Descargar GLB**. Sustituye el
   archivo del mismo nombre en `game/santander_stories/pack_01_raqueros/personajes/`.
   Godot lo reimporta; conserva la escena envolvente `.tscn`. Los GLB usan materiales
   planos sin mapas normales. Deja desactivada la generación de tangentes.

Los GLB del Taller están en metros, con los pies en Y=0 y piezas con nombres
propios para la malla, las manos y la cara. Son estáticos: no tienen esqueleto,
animaciones faciales ni anclajes a huesos. Antes de animar a mano la actuación de
los raqueros, se define el rig y se colocan los anclajes que requiera la escena.
Los clips y vestuario intercambiable anteriores no se aplican a estas mallas.

```powershell
godot --headless --path game --script "res://santander_stories/pack_01_raqueros/escenas_prueba/MuergoSmokeTest.gd"
```

## Pack anterior (referencia)

La prueba anterior sigue disponible como `PlatoPruebaAnimacionesLegado.tscn`,
con sus personajes, vestuario, clips y conexiones de atrezo. Lo siguiente
corresponde a ese pack anterior, no a las variantes del Taller.

## Inventario de archivos

### Fuentes editables (Blender 5.0 y scripts)
- `fuentes_assets/santander_stories/pack_01_raqueros/scripts/common_rig.py` — Esqueleto humanoide común (60 huesos), skinning suave, transferencia de pesos, solver IK analítico de 2 huesos y generador de las 6 animaciones base editables a 30 fps.
- `fuentes_assets/santander_stories/pack_01_raqueros/scripts/build_character_base.py` — Generador procedural de `adulto_base` y `nino_base` con sus capas de vestuario, peinados, gorros y shape keys.
- `fuentes_assets/santander_stories/pack_01_raqueros/scripts/build_props.py` — Generador de la moneda (con texturas PBR 512×512), papel blanco (envuelto y suelto) y piedra del fondo (con textura albedo 256×256).
- `fuentes_assets/santander_stories/pack_01_raqueros/scripts/verify_pack.py` — Validador binario de `.glb` y cinemática de apoyo de pies en Blender.
- `fuentes_assets/santander_stories/pack_01_raqueros/scripts/render_contact_sheets.py` — Generador de hojas de contacto visuales en Cycles.
- `fuentes_assets/santander_stories/pack_01_raqueros/blend/adulto_base.blend`
- `fuentes_assets/santander_stories/pack_01_raqueros/blend/nino_base.blend`
- `fuentes_assets/santander_stories/pack_01_raqueros/blend/props_raqueros.blend`

### Activos listos para Godot 4.7 (`game/santander_stories/pack_01_raqueros/`)
- **Personajes:**
  - `personajes/adulto_base.glb` y `personajes/ActorAdulto.tscn`
  - `personajes/nino_base.glb` y `personajes/ActorNino.tscn`
  - `personajes/ActorBase.gd` (`@tool`, `class_name StoryActor`)
- **Objetos:**
  - `objetos/moneda_raqueros.glb` y `objetos/MonedaRaqueros.tscn`
  - `objetos/papel_blanco_envuelto.glb`, `objetos/papel_blanco_suelto.glb` y `objetos/PapelBlanco.tscn`
  - `objetos/piedra_fondo.glb` y `objetos/PiedraFondo.tscn`
  - `objetos/StoryProp.gd` (`@tool`, `class_name StoryProp`)
- **Pruebas aisladas:**
  - `escenas_prueba/PlatoPruebaAnimacionesLegado.tscn` + `PlatoPruebaPack01.gd`
  - `escenas_prueba/Pack01SmokeTest.gd`

No se modifica ningún archivo del mapa, edificios ni otros encargos.

## Dos bases reutilizables y proporciones por edad

| Base | Altura en reposo | Proporción cabeza/cuerpo | Planta de pies |
| --- | --- | --- | --- |
| `adulto_base` | `1.74 m` | ~1 : 7.1 (hombros más anchos, piernas largas) | `Y = 0.0 m` |
| `nino_base` | `1.38 m` | ~1 : 6.0 (cráneo proporcionalmente mayor, rostro juvenil) | `Y = 0.0 m` |

Ambas bases comparten exactamente la misma jerarquía y nombres de **60 huesos** compatibilizados con `SkeletonProfileHumanoid` de Godot 4 (frente `+Z` en Godot / `-Y` en Blender, arriba `+Y` en Godot / `+Z` en Blender):

- **Columna y cabeza:** `Root` → `Hips` → `Spine` → `Chest` → `UpperChest` → `Neck` → `Head`, más `Jaw`, `LeftEye`, `RightEye`, `Socket_Head` y `Socket_Mouth`.
- **Brazos (`Left` y `Right`):** `*Shoulder` → `*UpperArm` → `*LowerArm` → `*Hand` (`Socket_Hand_L` / `Socket_Hand_R`), más 5 dedos articulados con 3 huesos cada uno (`*ThumbMetacarpal/Proximal/Distal` y `*Index/Middle/Ring/Little` con `Proximal/Intermediate/Distal`).
- **Piernas (`Left` y `Right`):** `*UpperLeg` → `*LowerLeg` → `*Foot` → `*Toes`.

## Capas intercambiables, presets y blend shapes

- **Ropa (skinned al `Skeleton3D`, sigue el esqueleto del cuerpo):**
  - *Superior (`prenda_superior`):* `ropa_epoca_camisa_muelle` (s. XIX), `ropa_actual_camiseta`, `ropa_actual_sudadera`, `ropa_actual_chaqueta_nautica`.
  - *Capa exterior (`prenda_chaqueton`):* `chaqueton_epoca` (`ropa_epoca_chaqueton_muergo` con cordel/bramante a la cintura en niño, `ropa_epoca_chaqueton` en adulto) superponible para que Muergo pueda quitarse el chaquetón antes de tirarse al agua.
  - *Inferior (`prenda_inferior`):* `ropa_epoca_pantalon_remangado`, `ropa_epoca_calzon_bano` (niño), `ropa_actual_pantalon_vaquero`, `ropa_actual_pantalon_corto`, `ropa_actual_falda_paseo` (falda con mallas).
  - *Calzado (`calzado`):* `descalzo`, `calzado_epoca_alpargatas`, `calzado_actual_zapatillas`.
- **Pelo y gorros (emparentados al hueso `Head` → siguen la cabeza):**
  - *Peinados (`peinado`):* `pelo_corto_despeinado`, `pelo_corto_peinado`, `pelo_media_melena`, `pelo_coleta`, `pelo_rizado`, `pelo_rapado`.
  - *Gorros (`gorro`):* `gorro_boina_epoca`, `gorro_gorra_marinera`, `gorro_gorra_actual`, `gorro_gorro_lana`.
- **Variedad por instancia (`ActorBase.gd`):** duplica los materiales por actor para cambiar `tono_piel_preset` / `color_piel`, `color_pelo`, `color_ojos` y tintes de cada prenda sin rehacer el modelo.
- **Shape Keys (`Cuerpo` y siluetas sincronizadas en ropa):**
  - *Siluetas:* `silueta_delgada`, `silueta_robusta`, `silueta_hombros_anchos`, `silueta_cadera_suave`.
  - *Rostro:* `cara_ancha`, `cara_alargada`, `nariz_respingona`, `nariz_prominente`, `cejas_marcadas`, `mejillas_llenas`.
  - *Expresiones:* `expr_sonrisa`, `expr_ceno`, `expr_sorpresa`, `expr_parpadeo`, `expr_boca_abierta`, `expr_morder_moneda`.
  - *Presets rápidos (`preset_personaje`):* `MUERGO_CHAQUETON`, `MUERGO_SALTO`, `SULA_EPOCA`, `ANDRES_EPOCA`, `NINA_PASEO_ACTUAL`, `ADULTO_PASEO_ACTUAL`, `ADULTA_PASEO_ACTUAL`, `MARINERO_EPOCA`.

## Animaciones base editables (30 fps)

1. `peso_pie_a_pie` (3.6 s, bucle): desplazamiento orgánico del peso de un pie al otro con pies clavados en el suelo, contrapposto de torso y respiración sutil.
2. `caminar_pasos` (3.0 s): secuencia de 4 pasos desde reposo hasta parada suave, con apoyo real de talón a puntera y balanceo natural de pelvis y brazos.
3. `coger_y_mostrar` (3.2 s): anticipación, alcance de mano derecha, agarre cerrando los 5 dedos y elevación frontal para enseñar un objeto.
4. `pose_sentado` (0.4 s): postura sentada de prueba para comprobar caderas, rodillas y ajuste de vestuario.
5. `pose_antes_salto` (0.4 s): postura inclinada antes del salto del muelle para comprobar espalda, hombros y rodillas.
6. `pose_moneda_dientes` (0.4 s): cabeza alzada con mandíbula ajustada para sujetar la moneda entre los dientes.

## Objetos independientes y dirección en rodaje

- **`MonedaRaqueros.tscn` (`moneda_raqueros.glb`):** moneda de bronce envejecido (~32.6 mm de diámetro, 3.2 mm de grosor) con listel, gráfila perlada, canto estriado y relieve con mapas PBR (`albedo`, `normal`, `ORM`) pensada para primer plano. Incluye marcadores `Grip_Hand` y `Grip_Teeth`.
  - Para sujetarla en la mano derecha: `moneda.attach_to_actor(actor, "Socket_Hand_R", "Grip_Hand")`
  - Para sujetarla entre los dientes de Muergo: `moneda.attach_to_actor(muergo, "Socket_Mouth", "Grip_Teeth")` (y activar `muergo.expr_morder_moneda = 1.0`)
  - Para soltarla y animarla cayendo aparte (p. ej. al agua): `moneda.release_to_parent(escena_rodaje)` (conserva `global_transform`).
- **`PapelBlanco.tscn`:** alterna `estado_papel` entre `"envuelto"` (`papel_blanco_envuelto.glb`, para envolver la moneda al lanzarla) y `"suelto"` (`papel_blanco_suelto.glb`, hoja desplegada bajo el agua).
- **`PiedraFondo.tscn` (`piedra_fondo.glb`):** piedra costera (~0.41 × 0.24 × 0.32 m) con base en `Y = 0` y textura húmeda con verdín para moverla aparte bajo el agua.

## Comandos de regeneración y verificación

```powershell
# Regenerar objetos 3D (.blend y .glb)
& "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe" --background --python "fuentes_assets/santander_stories/pack_01_raqueros/scripts/build_props.py"

# Regenerar adulto_base y nino_base (.blend y .glb)
& "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe" --background --python "fuentes_assets/santander_stories/pack_01_raqueros/scripts/build_character_base.py" -- --base ambos

# Validación binaria de .glb y cinemática de apoyo de pies en Blender
python "fuentes_assets/santander_stories/pack_01_raqueros/scripts/verify_pack.py"
& "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe" --background --python "fuentes_assets/santander_stories/pack_01_raqueros/scripts/verify_pack.py" -- --kinematics

# Smoke test en Godot 4.7 (en un equipo con Godot 4.7 instalado)
godot --headless --path game --script "res://santander_stories/pack_01_raqueros/escenas_prueba/Pack01SmokeTest.gd"
```
