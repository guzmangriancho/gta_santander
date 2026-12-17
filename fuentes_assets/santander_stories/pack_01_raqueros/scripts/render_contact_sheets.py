"""Renderizador de hojas de contacto visuales para inspeccion del Pack 01.

Genera 5 hojas PNG en scratch/previews/ mostrando:
  01_proporciones_siluetas.png
  02_vestuario_reparto.png
  03_articulaciones_manos.png
  04_animaciones_filmstrip.png
  05_objetos_closeup.png

Uso:
  blender --background --python render_contact_sheets.py -- <out_dir>
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PACK_DIR = SCRIPT_DIR.parent
REPO_ROOT = PACK_DIR.parents[2]
BLEND_DIR = PACK_DIR / "blend"
GAME_OBJ_DIR = REPO_ROOT / "game" / "santander_stories" / "pack_01_raqueros" / "objetos"


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _setup_studio(res_x: int = 1280, res_y: int = 720, samples: int = 24) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Iluminacion de estudio limpia con cielo suave
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.76, 0.82, 0.88, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    # Sol principal (Santander daylight mood)
    sun_data = bpy.data.lights.new("KeySun", type="SUN")
    sun_data.energy = 2.8
    sun_data.angle = math.radians(3.5)
    sun_data.color = (1.0, 0.97, 0.92)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    sun_obj.rotation_euler = (math.radians(48.0), math.radians(12.0), math.radians(-35.0))
    scene.collection.objects.link(sun_obj)

    # Luz de relleno suave
    fill_data = bpy.data.lights.new("FillLight", type="AREA")
    fill_data.energy = 120.0
    fill_data.size = 4.0
    fill_data.color = (0.85, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (2.5, -3.5, 2.2)
    fill_obj.rotation_euler = (math.radians(65.0), 0.0, math.radians(35.0))
    scene.collection.objects.link(fill_obj)

    # Camara
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def _add_checker_floor(size: float = 12.0) -> None:
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size * 0.5)
    me = bpy.data.meshes.new("StudioFloor")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("StudioFloor", me)
    bpy.context.scene.collection.objects.link(obj)

    mat = bpy.data.materials.new("MatFloor")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.88
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    checker = nt.nodes.new("ShaderNodeTexChecker")
    checker.inputs["Scale"].default_value = size * 2.0
    checker.inputs["Color1"].default_value = (0.68, 0.67, 0.64, 1.0)
    checker.inputs["Color2"].default_value = (0.58, 0.57, 0.54, 1.0)
    nt.links.new(tex_coord.outputs["Object"], checker.inputs["Vector"])
    nt.links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])
    obj.data.materials.append(mat)


def _aim_camera(cam: bpy.types.Object, eye: Tuple[float, float, float], target: Tuple[float, float, float], lens: float = 50.0) -> None:
    cam.location = Vector(eye)
    direction = Vector(target) - Vector(eye)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def _render_to(path: Path) -> None:
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def _append_character(
    kind: str,
    prefix: str,
    loc: Tuple[float, float, float] = (0, 0, 0),
    rot_z_deg: float = 0.0,
) -> Tuple[bpy.types.Object, Dict[str, bpy.types.Object]]:
    """Carga una instancia independiente de adulto_base o nino_base desde .blend."""
    blend_path = BLEND_DIR / f"{kind}_base.blend"
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
        data_to.actions = list(data_from.actions)

    objs: Dict[str, bpy.types.Object] = {}
    arm_obj: Optional[bpy.types.Object] = None
    for ob in data_to.objects:
        if ob is None:
            continue
        orig_name = ob.name.split(".")[0]
        # Si ya existia con ese nombre, limpiar sufijo .001 del nombre logico
        for base_cand in (
            "Esqueleto", "Cuerpo",
            "ropa_epoca_camisa_muelle", "ropa_epoca_chaqueton_muergo", "ropa_epoca_chaqueton",
            "ropa_epoca_pantalon_remangado", "ropa_epoca_calzon_bano",
            "ropa_actual_camiseta", "ropa_actual_sudadera", "ropa_actual_chaqueta_nautica",
            "ropa_actual_pantalon_vaquero", "ropa_actual_pantalon_corto", "ropa_actual_falda_paseo",
            "calzado_epoca_alpargatas", "calzado_actual_zapatillas",
            "pelo_corto_despeinado", "pelo_corto_peinado", "pelo_media_melena",
            "pelo_coleta", "pelo_rizado", "pelo_rapado",
            "gorro_boina_epoca", "gorro_gorra_marinera", "gorro_gorra_actual", "gorro_gorro_lana",
        ):
            if ob.name.startswith(base_cand):
                orig_name = base_cand
                break
        ob.name = f"{prefix}_{orig_name}"
        bpy.context.scene.collection.objects.link(ob)
        objs[orig_name] = ob
        if ob.type == "ARMATURE":
            arm_obj = ob

    assert arm_obj is not None
    arm_obj.location = Vector(loc)
    arm_obj.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")

    # Duplicar materiales para tinte por instancia
    mat_map: Dict[str, bpy.types.Material] = {}
    for key, ob in objs.items():
        if ob.type != "MESH":
            continue
        for idx, mat in enumerate(ob.data.materials):
            if mat is None:
                continue
            mkey = mat.name.split(".")[0]
            if mkey not in mat_map:
                dup = mat.copy()
                dup.name = f"{prefix}_{mkey}"
                mat_map[mkey] = dup
            ob.data.materials[idx] = mat_map[mkey]

    return arm_obj, objs


def _configure_actor(
    objs: Dict[str, bpy.types.Object],
    top: Optional[str],
    outer: Optional[str],
    bottom: Optional[str],
    footwear: Optional[str],
    hair: Optional[str],
    hat: Optional[str],
    colors: Optional[Dict[str, Tuple[float, float, float]]] = None,
    shapes: Optional[Dict[str, float]] = None,
) -> None:
    colors = colors or {}
    shapes = shapes or {}

    all_tops = ("ropa_epoca_camisa_muelle", "ropa_actual_camiseta", "ropa_actual_sudadera", "ropa_actual_chaqueta_nautica")
    all_outers = ("ropa_epoca_chaqueton_muergo", "ropa_epoca_chaqueton")
    all_bots = ("ropa_epoca_pantalon_remangado", "ropa_epoca_calzon_bano", "ropa_actual_pantalon_vaquero", "ropa_actual_pantalon_corto", "ropa_actual_falda_paseo")
    all_shoes = ("calzado_epoca_alpargatas", "calzado_actual_zapatillas")
    all_hairs = ("pelo_corto_despeinado", "pelo_corto_peinado", "pelo_media_melena", "pelo_coleta", "pelo_rizado", "pelo_rapado")
    all_hats = ("gorro_boina_epoca", "gorro_gorra_marinera", "gorro_gorra_actual", "gorro_gorro_lana")

    for k in all_tops:
        if k in objs:
            objs[k].hide_render = (k != top)
            objs[k].hide_viewport = (k != top)
    for k in all_outers:
        if k in objs:
            objs[k].hide_render = (k != outer)
            objs[k].hide_viewport = (k != outer)
    for k in all_bots:
        if k in objs:
            objs[k].hide_render = (k != bottom)
            objs[k].hide_viewport = (k != bottom)
    for k in all_shoes:
        if k in objs:
            objs[k].hide_render = (k != footwear)
            objs[k].hide_viewport = (k != footwear)
    for k in all_hairs:
        if k in objs:
            objs[k].hide_render = (k != hair)
            objs[k].hide_viewport = (k != hair)
    for k in all_hats:
        if k in objs:
            objs[k].hide_render = (k != hat)
            objs[k].hide_viewport = (k != hat)

    # Colores
    for ob in objs.values():
        if ob.type != "MESH":
            continue
        for mat in ob.data.materials:
            if mat is None:
                continue
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf is None:
                continue
            for mkey, rgb in colors.items():
                if mkey in mat.name:
                    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)

    # Shape keys
    has_top = (top is not None) or (outer is not None)
    has_bot = (bottom is not None) and (bottom != "ropa_epoca_calzon_bano")
    eff_shapes = dict(shapes)
    eff_shapes.setdefault("ocultar_torso_bajo_ropa", 1.0 if has_top else 0.0)
    eff_shapes.setdefault("ocultar_piernas_bajo_ropa", 1.0 if has_bot else 0.0)

    for ob in objs.values():
        if ob.type == "MESH" and ob.data.shape_keys:
            for sk_name, val in eff_shapes.items():
                kb = ob.data.shape_keys.key_blocks.get(sk_name)
                if kb is not None:
                    kb.value = val


def _set_action_frame(arm: bpy.types.Object, action_base_name: str, frame: int) -> None:
    if arm.animation_data is None:
        arm.animation_data_create()
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    # Buscar la accion que coincide con action_base_name (puede llevar sufijo .001 si se cargo varias veces)
    act = None
    for a in bpy.data.actions:
        if a.name == action_base_name or a.name.startswith(action_base_name + "."):
            act = a
            # Preferir la que pertenece al mismo lote de carga (ultima)
    if act is not None:
        arm.animation_data.action = act
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def _compose_grid(panel_paths: List[Tuple[str, Path]], out_path: Path, cols: int = 2) -> None:
    loaded = []
    for _, p in panel_paths:
        img = bpy.data.images.load(str(p))
        w, h = img.size
        arr = np.empty((h, w, 4), dtype=np.float32)
        img.pixels.foreach_get(arr.ravel())
        loaded.append(arr)
        bpy.data.images.remove(img)

    h, w, _ = loaded[0].shape
    rows = math.ceil(len(loaded) / cols)
    canvas = np.zeros((h * rows, w * cols, 4), dtype=np.float32)
    canvas[:, :, 0:3] = 0.12
    canvas[:, :, 3] = 1.0
    for idx, arr in enumerate(loaded):
        r = idx // cols
        c = idx % cols
        # Invertir fila respecto a top-down para que fila 0 quede arriba en imagen Blender (bottom-up)
        y0 = (rows - 1 - r) * h
        x0 = c * w
        canvas[y0 : y0 + h, x0 : x0 + w, :] = arr

    out_img = bpy.data.images.new(out_path.stem, width=w * cols, height=h * rows, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)


def render_sheet_01(out_dir: Path) -> None:
    """01_proporciones_siluetas.png: Adulto vs Nino + siluetas."""
    _clear_scene()
    cam = _setup_studio(1400, 760, samples=20)
    _add_checker_floor(14.0)

    # 1. Adulto frente, 2. Adulto perfil, 3. Nino frente, 4. Nino perfil, 5. Adulto robusta, 6. Nino delgado
    a1, o_a1 = _append_character("adulto", "a1", (-1.85, 0.0, 0.0), 0.0)
    _configure_actor(o_a1, "ropa_actual_camiseta", None, "ropa_actual_pantalon_corto", "calzado_actual_zapatillas", "pelo_corto_peinado", None)

    a2, o_a2 = _append_character("adulto", "a2", (-0.95, 0.0, 0.0), 82.0)
    _configure_actor(o_a2, "ropa_actual_camiseta", None, "ropa_actual_pantalon_corto", "calzado_actual_zapatillas", "pelo_corto_peinado", None)

    n1, o_n1 = _append_character("nino", "n1", (-0.15, 0.0, 0.0), 0.0)
    _configure_actor(o_n1, "ropa_actual_camiseta", None, "ropa_actual_pantalon_corto", "calzado_actual_zapatillas", "pelo_corto_despeinado", None)

    n2, o_n2 = _append_character("nino", "n2", (0.65, 0.0, 0.0), 82.0)
    _configure_actor(o_n2, "ropa_actual_camiseta", None, "ropa_actual_pantalon_corto", "calzado_actual_zapatillas", "pelo_corto_despeinado", None)

    a3, o_a3 = _append_character("adulto", "a3", (1.50, 0.0, 0.0), -18.0)
    _configure_actor(
        o_a3, "ropa_actual_camiseta", None, "ropa_actual_pantalon_vaquero", "calzado_actual_zapatillas", "pelo_rizado", None,
        colors={"mat_piel": (0.54, 0.37, 0.27), "mat_ropa_superior": (0.28, 0.50, 0.68)},
        shapes={"silueta_robusta": 1.0, "silueta_hombros_anchos": 0.7, "cara_ancha": 0.8},
    )

    n3, o_n3 = _append_character("nino", "n3", (2.35, 0.0, 0.0), -18.0)
    _configure_actor(
        o_n3, "ropa_actual_sudadera", None, "ropa_actual_falda_paseo", "calzado_actual_zapatillas", "pelo_coleta", None,
        colors={"mat_piel": (0.92, 0.77, 0.67), "mat_ropa_superior": (0.82, 0.42, 0.34)},
        shapes={"silueta_delgada": 0.8, "mejillas_llenas": 0.6},
    )

    _aim_camera(cam, (0.25, -7.2, 1.15), (0.25, 0.0, 0.88), lens=44.0)
    _render_to(out_dir / "01_proporciones_siluetas.png")


def render_sheet_02(out_dir: Path) -> None:
    """02_vestuario_reparto.png: Reparto completo epoca y actual + variedad piel/gorros."""
    _clear_scene()
    cam = _setup_studio(1500, 780, samples=20)
    _add_checker_floor(16.0)

    cast = [
        ("nino", "muergo1", (-2.6, 0.0, 0.0), 12.0,
         "ropa_epoca_camisa_muelle", "ropa_epoca_chaqueton_muergo", "ropa_epoca_pantalon_remangado", None, "pelo_corto_despeinado", "gorro_boina_epoca",
         {"mat_piel": (0.75, 0.55, 0.42), "mat_ropa_superior": (0.76, 0.72, 0.63), "mat_ropa_chaqueton": (0.20, 0.21, 0.24), "mat_ropa_inferior": (0.32, 0.29, 0.25), "mat_gorro": (0.16, 0.16, 0.19)},
         {"silueta_robusta": 0.35, "silueta_hombros_anchos": 0.45}),
        ("nino", "muergo2", (-1.75, 0.0, 0.0), -10.0,
         None, None, "ropa_epoca_calzon_bano", None, "pelo_corto_despeinado", None,
         {"mat_piel": (0.75, 0.55, 0.42), "mat_ropa_inferior": (0.42, 0.38, 0.32)},
         {"silueta_robusta": 0.35, "silueta_hombros_anchos": 0.45}),
        ("nino", "sula", (-0.90, 0.0, 0.0), 8.0,
         "ropa_epoca_camisa_muelle", None, "ropa_epoca_pantalon_remangado", "calzado_epoca_alpargatas", "pelo_corto_peinado", "gorro_gorra_marinera",
         {"mat_piel": (0.85, 0.67, 0.54), "mat_ropa_superior": (0.84, 0.80, 0.72), "mat_gorro": (0.18, 0.24, 0.34)},
         {"silueta_delgada": 0.40}),
        ("nino", "nina", (-0.05, 0.0, 0.0), -6.0,
         "ropa_actual_sudadera", None, "ropa_actual_falda_paseo", "calzado_actual_zapatillas", "pelo_coleta", None,
         {"mat_piel": (0.92, 0.77, 0.67), "mat_pelo": (0.42, 0.28, 0.16), "mat_ropa_superior": (0.80, 0.38, 0.32), "mat_ropa_inferior": (0.22, 0.32, 0.48)},
         {"silueta_delgada": 0.25}),
        ("adulto", "ad_act", (0.90, 0.0, 0.0), 10.0,
         "ropa_actual_chaqueta_nautica", None, "ropa_actual_pantalon_vaquero", "calzado_actual_zapatillas", "pelo_corto_peinado", "gorro_gorra_actual",
         {"mat_piel": (0.34, 0.22, 0.16), "mat_pelo": (0.08, 0.07, 0.07), "mat_ropa_superior": (0.16, 0.36, 0.56), "mat_gorro": (0.76, 0.24, 0.18)},
         {}),
        ("adulto", "ada_act", (1.85, 0.0, 0.0), -8.0,
         "ropa_actual_sudadera", None, "ropa_actual_falda_paseo", "calzado_actual_zapatillas", "pelo_media_melena", "gorro_gorro_lana",
         {"mat_piel": (0.72, 0.58, 0.44), "mat_pelo": (0.28, 0.16, 0.10), "mat_ropa_superior": (0.76, 0.68, 0.54), "mat_gorro": (0.58, 0.22, 0.24)},
         {"silueta_cadera_suave": 0.55}),
        ("adulto", "mar_ep", (2.80, 0.0, 0.0), -14.0,
         "ropa_epoca_camisa_muelle", "ropa_epoca_chaqueton", "ropa_epoca_pantalon_remangado", "calzado_epoca_alpargatas", "pelo_rapado", "gorro_boina_epoca",
         {"mat_piel": (0.54, 0.37, 0.27), "mat_ropa_chaqueton": (0.19, 0.22, 0.26)},
         {"silueta_hombros_anchos": 0.65, "silueta_robusta": 0.25}),
    ]
    for kind, pfx, loc, rz, top, out, bot, sho, hair, hat, cols, shps in cast:
        _, objs = _append_character(kind, pfx, loc, rz)
        _configure_actor(objs, top, out, bot, sho, hair, hat, cols, shps)

    _aim_camera(cam, (0.10, -8.2, 1.25), (0.10, 0.0, 0.90), lens=44.0)
    _render_to(out_dir / "02_vestuario_reparto.png")


def render_sheet_03(out_dir: Path) -> None:
    """03_articulaciones_manos.png: Expresiones, mano con moneda, sentado, antes del salto."""
    tmp = out_dir / "_tmp03"
    tmp.mkdir(parents=True, exist_ok=True)
    panels: List[Tuple[str, Path]] = []

    # Panel A: Rostro y expresiones (3 cabezas de nino)
    _clear_scene()
    cam = _setup_studio(640, 420, samples=20)
    for idx, (pfx, expr, hair) in enumerate([
        ("e1", {"expr_sonrisa": 1.0}, "pelo_corto_peinado"),
        ("e2", {"expr_ceno": 1.0, "cejas_marcadas": 1.0}, "pelo_corto_despeinado"),
        ("e3", {"expr_sorpresa": 1.0, "expr_boca_abierta": 0.6}, "pelo_coleta"),
    ]):
        _, objs = _append_character("nino", pfx, ((idx - 1) * 0.36, 0.0, 0.0), 0.0)
        _configure_actor(objs, "ropa_epoca_camisa_muelle", None, "ropa_epoca_pantalon_remangado", None, hair, None, shapes=expr)
    _aim_camera(cam, (0.0, -1.05, 1.29), (0.0, -0.05, 1.25), lens=65.0)
    pA = tmp / "pA.png"
    _render_to(pA)
    panels.append(("Rostro y expresiones", pA))

    # Panel B: Mano derecha agarrando moneda en coger_y_mostrar (frame 56)
    _clear_scene()
    cam = _setup_studio(640, 420, samples=24)
    arm, objs = _append_character("nino", "hand", (0.0, 0.0, 0.0), 0.0)
    _configure_actor(objs, "ropa_epoca_camisa_muelle", None, "ropa_epoca_pantalon_remangado", None, "pelo_corto_despeinado", None)
    _set_action_frame(arm, "coger_y_mostrar", 56)
    # Cargar moneda y colocarla en el centro exacto de Socket_Hand_R
    bpy.ops.wm.append(
        filepath=str(BLEND_DIR / "props_raqueros.blend"),
        directory=str(BLEND_DIR / "props_raqueros.blend" / "Object"),
        filename="MonedaRaqueros",
    )
    coin = bpy.data.objects["MonedaRaqueros"]
    sock_world = arm.matrix_world @ arm.pose.bones["Socket_Hand_R"].matrix
    # Desplazar ligeramente hacia la cara de la palma (+Z local del socket) para verse entre palma y dedos
    coin.matrix_world = sock_world @ Matrix.Translation(Vector((0.0, 0.0, 0.012))) @ Euler((math.radians(8.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    hand_pos = coin.matrix_world.translation
    _aim_camera(cam, (hand_pos.x - 0.06, hand_pos.y - 0.20, hand_pos.z + 0.10), tuple(hand_pos), lens=68.0)
    pB = tmp / "pB.png"
    _render_to(pB)
    panels.append(("Agarre mano derecha + moneda", pB))

    # Panel C: Pose sentado con chaqueton y pantalon remangado
    _clear_scene()
    cam = _setup_studio(640, 420, samples=20)
    _add_checker_floor(6.0)
    arm, objs = _append_character("nino", "sit", (0.0, 0.0, 0.0), 0.0)
    _configure_actor(objs, "ropa_epoca_camisa_muelle", "ropa_epoca_chaqueton_muergo", "ropa_epoca_pantalon_remangado", "calzado_epoca_alpargatas", "pelo_corto_despeinado", "gorro_boina_epoca")
    _set_action_frame(arm, "pose_sentado", 6)
    _aim_camera(cam, (-1.6, -1.6, 0.95), (0.0, -0.05, 0.55), lens=48.0)
    pC = tmp / "pC.png"
    _render_to(pC)
    panels.append(("Pose sentado (chaqueton + pantalon)", pC))

    # Panel D: Pose antes del salto (raquero descalzo en calzon)
    _clear_scene()
    cam = _setup_studio(640, 420, samples=20)
    _add_checker_floor(6.0)
    arm, objs = _append_character("nino", "jump", (0.0, 0.0, 0.0), 0.0)
    _configure_actor(objs, None, None, "ropa_epoca_calzon_bano", None, "pelo_corto_despeinado", None)
    _set_action_frame(arm, "pose_antes_salto", 6)
    _aim_camera(cam, (-1.6, -1.4, 0.88), (0.0, -0.08, 0.58), lens=48.0)
    pD = tmp / "pD.png"
    _render_to(pD)
    panels.append(("Pose antes del salto", pD))

    _compose_grid(panels, out_dir / "03_articulaciones_manos.png", cols=2)


def render_sheet_04(out_dir: Path) -> None:
    """04_animaciones_filmstrip.png: 3 filas x 5 fotogramas clave sobre suelo cuadriculado."""
    tmp = out_dir / "_tmp04"
    tmp.mkdir(parents=True, exist_ok=True)
    panels: List[Tuple[str, Path]] = []

    rows = [
        ("peso_pie_a_pie", "adulto", [1, 27, 54, 81, 108], (1.3, -2.5, 1.05), (0.0, 0.0, 0.85)),
        ("caminar_pasos", "adulto", [1, 22, 44, 66, 88], (2.2, -2.2, 1.10), (0.0, -0.75, 0.85)),
        ("coger_y_mostrar", "nino", [1, 26, 36, 56, 78], (1.1, -2.0, 0.90), (0.0, -0.05, 0.70)),
    ]
    for anim_name, kind, frames, eye, target in rows:
        for fr in frames:
            _clear_scene()
            cam = _setup_studio(340, 340, samples=12)
            _add_checker_floor(8.0)
            arm, objs = _append_character(kind, "anim", (0.0, 0.0, 0.0), 0.0)
            if kind == "adulto":
                _configure_actor(objs, "ropa_actual_chaqueta_nautica", None, "ropa_actual_pantalon_vaquero", "calzado_actual_zapatillas", "pelo_corto_peinado", None)
            else:
                _configure_actor(objs, "ropa_epoca_camisa_muelle", None, "ropa_epoca_pantalon_remangado", "calzado_epoca_alpargatas", "pelo_corto_despeinado", None)
            _set_action_frame(arm, anim_name, fr)
            _aim_camera(cam, eye, target, lens=42.0)
            fp = tmp / f"{anim_name}_{fr}.png"
            _render_to(fp)
            panels.append((f"{anim_name} f{fr}", fp))

    _compose_grid(panels, out_dir / "04_animaciones_filmstrip.png", cols=5)


def render_sheet_05(out_dir: Path) -> None:
    """05_objetos_closeup.png: Moneda primer plano, en dientes, papel y piedra."""
    tmp = out_dir / "_tmp05"
    tmp.mkdir(parents=True, exist_ok=True)
    panels: List[Tuple[str, Path]] = []

    def append_prop(name: str, loc: Tuple[float, float, float], rot_deg: Tuple[float, float, float]) -> bpy.types.Object:
        bpy.ops.wm.append(
            filepath=str(BLEND_DIR / "props_raqueros.blend"),
            directory=str(BLEND_DIR / "props_raqueros.blend" / "Object"),
            filename=name,
        )
        ob = bpy.data.objects[name]
        ob.location = Vector(loc)
        ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
        return ob

    # Panel A: Moneda (anverso, canto, reverso)
    _clear_scene()
    cam = _setup_studio(640, 420, samples=32)
    c1 = append_prop("MonedaRaqueros", (-0.025, 0.0, 0.018), (72.0, 0.0, 15.0))
    c2_mesh = c1.data
    c2 = bpy.data.objects.new("Moneda2", c2_mesh)
    bpy.context.scene.collection.objects.link(c2)
    c2.location = Vector((0.022, 0.0, 0.018))
    c2.rotation_euler = Euler((math.radians(-78.0), math.radians(15.0), math.radians(165.0)), "XYZ")
    _aim_camera(cam, (0.0, -0.105, 0.042), (0.0, 0.0, 0.016), lens=75.0)
    pA = tmp / "pA.png"
    _render_to(pA)
    panels.append(("Moneda: relieve y canto estriado", pA))

    # Panel B: Moneda entre los dientes de Muergo
    _clear_scene()
    cam = _setup_studio(640, 420, samples=24)
    arm, objs = _append_character("nino", "bite", (0.0, 0.0, 0.0), 0.0)
    _configure_actor(
        objs, None, None, "ropa_epoca_calzon_bano", None, "pelo_corto_despeinado", None,
        colors={"mat_piel": (0.75, 0.55, 0.42)},
        shapes={"expr_morder_moneda": 1.0, "cejas_marcadas": 0.65},
    )
    _set_action_frame(arm, "pose_moneda_dientes", 6)
    coin = append_prop("MonedaRaqueros", (0, 0, 0), (0, 0, 0))
    # Colocar moneda en Socket_Mouth usando el mismo offset que Grip_Teeth
    sock_m = arm.matrix_world @ arm.pose.bones["Socket_Mouth"].matrix
    # Socket_Mouth tiene Y apuntando adelante (-Y mundo), Z arriba (+Z mundo)
    coin.matrix_world = sock_m @ Matrix.Translation(Vector((0.0, 0.0085, 0.0))) @ Euler((math.radians(8.0), math.radians(12.0), 0.0), "XYZ").to_matrix().to_4x4()
    m_loc = sock_m.translation
    _aim_camera(cam, (m_loc.x - 0.14, m_loc.y - 0.24, m_loc.z + 0.02), (m_loc.x, m_loc.y, m_loc.z + 0.01), lens=80.0)
    pB = tmp / "pB.png"
    _render_to(pB)
    panels.append(("Moneda entre dientes de Muergo", pB))

    # Panel C: Papel blanco (envuelto y suelto) + moneda
    _clear_scene()
    cam = _setup_studio(640, 420, samples=24)
    _add_checker_floor(1.5)
    append_prop("MonedaRaqueros", (-0.055, -0.02, 0.002), (0, 0, 0))
    append_prop("PapelBlancoEnvuelto", (0.0, 0.0, 0.008), (0, 0, 18.0))
    append_prop("PapelBlancoSuelto", (0.085, 0.01, 0.008), (0, 0, -24.0))
    _aim_camera(cam, (0.02, -0.26, 0.18), (0.02, 0.0, 0.01), lens=55.0)
    pC = tmp / "pC.png"
    _render_to(pC)
    panels.append(("Moneda + papel envuelto y suelto", pC))

    # Panel D: Piedra del fondo + papel saliendo de abajo
    _clear_scene()
    cam = _setup_studio(640, 420, samples=24)
    _add_checker_floor(2.0)
    append_prop("PiedraFondo", (0.0, 0.0, 0.0), (0, 0, 20.0))
    append_prop("PapelBlancoSuelto", (-0.12, -0.14, 0.006), (5.0, -4.0, 35.0))
    _aim_camera(cam, (-0.15, -0.78, 0.36), (-0.03, -0.04, 0.08), lens=50.0)
    pD = tmp / "pD.png"
    _render_to(pD)
    panels.append(("Piedra del fondo + papel blanco", pD))

    _compose_grid(panels, out_dir / "05_objetos_closeup.png", cols=2)


def main() -> None:
    out_dir = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path(r"C:\Users\guzma\.gemini\antigravity\brain\7b5a9060-7236-4978-9be8-1725234cf3f0\scratch\previews")
    out_dir.mkdir(parents=True, exist_ok=True)
    render_sheet_01(out_dir)
    render_sheet_02(out_dir)
    render_sheet_03(out_dir)
    render_sheet_04(out_dir)
    render_sheet_05(out_dir)
    print(f"OK previews en {out_dir}")


if __name__ == "__main__":
    main()
