"""Generador procedural en Blender 5.0 de los objetos del guion de Los Raqueros.

Objetos independientes (sin dependencia del mapa):
  - moneda_raqueros.glb: moneda 3D legible en primer plano con canto estriado,
    listel, relieve y mapas PBR empaquetados + nodos Grip_Hand y Grip_Teeth.
  - papel_blanco_envuelto.glb: envoltorio plegado para contener la moneda.
  - papel_blanco_suelto.glb: hoja arrugada desplegada para salir bajo la piedra.
  - piedra_fondo.glb: piedra costera del fondo marino con base estable en Z=0/Y=0.

Editable guardado en fuentes_assets/santander_stories/pack_01_raqueros/blend/props_raqueros.blend
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PACK_DIR = SCRIPT_DIR.parent
REPO_ROOT = PACK_DIR.parents[2]
TEX_DIR = PACK_DIR / "textures"
OBJ_OUT_DIR = REPO_ROOT / "game" / "santander_stories" / "pack_01_raqueros" / "objetos"


# ---------------------------------------------------------------------------
# Generacion de texturas PBR procedurales para primer plano
# ---------------------------------------------------------------------------

def _save_np_image_to_blender(name: str, rgba: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
    h, w, _ = rgba.shape
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    png_path = TEX_DIR / f"{name}.png"
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.update()
    img.filepath_raw = str(png_path)
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def _generate_coin_textures() -> Tuple[bpy.types.Image, bpy.types.Image, bpy.types.Image]:
    """Genera albedo, normal map y ORM (Occlusion/Roughness/Metallic) para la moneda 512x512."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # UV de cada cara: en disco unitario [-1, 1]
    u = (xx / (n - 1)) * 2.0 - 1.0
    v = (yy / (n - 1)) * 2.0 - 1.0
    r = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)

    # Relieve estilizado legible (anillo exterior, grafila perlada, corona y escudo/laurel central)
    h = np.zeros((n, n), dtype=np.float32)

    # Listel exterior (0.86 .. 0.98)
    rim = np.clip(1.0 - np.abs(r - 0.92) / 0.065, 0.0, 1.0)
    h = np.maximum(h, rim * 0.95)

    # Grafila perlada (44 cuentas en r = 0.80)
    bead_r = np.abs(r - 0.80) / 0.036
    bead_a = np.abs(np.sin(ang * 22.0))
    beads = np.clip(1.0 - bead_r, 0.0, 1.0) * np.clip((bead_a - 0.35) / 0.65, 0.0, 1.0)
    h = np.maximum(h, beads * 0.72)

    # Anillo interior fino
    inner_ring = np.clip(1.0 - np.abs(r - 0.68) / 0.022, 0.0, 1.0)
    h = np.maximum(h, inner_ring * 0.55)

    # Corona de laurel estilizada (0.50 .. 0.64) con hojas en angulo
    wreath_band = np.clip(1.0 - np.abs(r - 0.56) / 0.08, 0.0, 1.0)
    leaves = 0.5 + 0.5 * np.cos(ang * 14.0 + (r - 0.56) * 28.0)
    wreath_gap = np.clip((np.abs(u) + 0.08) * 3.0, 0.0, 1.0)
    h = np.maximum(h, wreath_band * leaves * wreath_gap * 0.62)

    # Escudo central estilizado + corona arriba
    shield_x = np.abs(u) / 0.28
    shield_y = (v + 0.04) / 0.32
    in_shield = (shield_x < 1.0) & (shield_y > -0.85) & (shield_y < (1.0 - 0.38 * shield_x * shield_x))
    shield_edge = np.clip(1.0 - np.abs(np.maximum(shield_x, (shield_y + 0.85) / 1.85) - 0.92) * 14.0, 0.0, 1.0)
    h[in_shield] = np.maximum(h[in_shield], 0.48)
    h = np.maximum(h, shield_edge * 0.70 * in_shield)

    # Cruz/cuarteles suaves en el escudo
    cross_v = (np.abs(u) < 0.032) & in_shield
    cross_h = (np.abs(v + 0.02) < 0.032) & in_shield
    h[cross_v | cross_h] = np.maximum(h[cross_v | cross_h], 0.76)

    # Corona superior sobre el escudo
    crown_mask = (np.abs(u) < 0.19) & (v > 0.28) & (v < 0.45)
    crown_peaks = np.clip(0.5 + 0.5 * np.cos(u * 38.0), 0.2, 1.0)
    h[crown_mask] = np.maximum(h[crown_mask], 0.68 * crown_peaks[crown_mask])

    # Microdesgaste y golpecitos de moneda antigua ("ronosa moneda")
    rng = np.random.default_rng(1885)
    noise = rng.normal(0.0, 0.03, (n, n)).astype(np.float32)
    # Suavizado ligero del ruido
    noise = (noise + np.roll(noise, 1, 0) + np.roll(noise, -1, 0) + np.roll(noise, 1, 1) + np.roll(noise, -1, 1)) / 5.0
    h = np.clip(h + noise * 0.6, 0.0, 1.0)

    # Normal map en espacio tangente
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 4.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 4.5
    nz = np.ones_like(h)
    norm_len = np.sqrt(gx * gx + gy * gy + nz * nz) + 1e-6
    nx = (-gx / norm_len) * 0.5 + 0.5
    ny = (-gy / norm_len) * 0.5 + 0.5
    nzz = (nz / norm_len) * 0.5 + 0.5
    normal_rgba = np.stack([nx, ny, nzz, np.ones_like(h)], axis=-1)

    # Albedo: patina oscura verdosa/marron en recovecos, bronce calido frotado en crestas
    wear = np.clip(h * 1.15 - 0.12, 0.0, 1.0)
    patina_col = np.array([0.24, 0.19, 0.13], dtype=np.float32)
    bronze_col = np.array([0.74, 0.54, 0.28], dtype=np.float32)
    albedo_rgb = patina_col * (1.0 - wear[..., None]) + bronze_col * wear[..., None]
    # Ligeras manchas de oxidacion
    stain = np.clip(0.5 + 0.5 * np.sin(u * 9.0 + v * 7.0) * np.cos(u * 5.0 - v * 11.0), 0.0, 1.0)
    albedo_rgb = albedo_rgb * (0.86 + 0.18 * stain[..., None])
    albedo_rgba = np.concatenate([np.clip(albedo_rgb, 0.0, 1.0), np.ones((n, n, 1), dtype=np.float32)], axis=-1)

    # ORM (R=AO, G=Roughness, B=Metallic) en Linear
    ao = np.clip(0.60 + 0.40 * h, 0.0, 1.0)
    rough = np.clip(0.68 - 0.40 * wear + 0.08 * (1.0 - stain), 0.22, 0.78)
    metal = np.clip(0.58 + 0.36 * wear, 0.50, 0.96)
    orm_rgba = np.stack([ao, rough, metal, np.ones_like(h)], axis=-1)

    img_alb = _save_np_image_to_blender("moneda_albedo", albedo_rgba, "sRGB")
    img_nrm = _save_np_image_to_blender("moneda_normal", normal_rgba, "Non-Color")
    img_orm = _save_np_image_to_blender("moneda_orm", orm_rgba, "Non-Color")
    return img_alb, img_nrm, img_orm


def _build_coin_material() -> bpy.types.Material:
    img_alb, img_nrm, img_orm = _generate_coin_textures()
    mat = bpy.data.materials.new(name="mat_moneda_bronce")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")

    tex_alb = nodes.new("ShaderNodeTexImage")
    tex_alb.image = img_alb
    links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nodes.new("ShaderNodeTexImage")
    tex_orm.image = img_orm
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_nrm = nodes.new("ShaderNodeTexImage")
    tex_nrm.image = img_nrm
    nrm_map = nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.15
    links.new(tex_nrm.outputs["Color"], nrm_map.inputs["Color"])
    links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _build_coin_object(mat_face: bpy.types.Material, mat_edge: bpy.types.Material) -> bpy.types.Object:
    """Construye la moneda 3D (32 mm diametro, 3.2 mm grosor) con canto estriado y listel real."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_seg = 64
    r_outer = 0.0160
    r_rim_in = 0.0138
    r_field = 0.0132
    r_med = 0.0085
    half_t_rim = 0.0016
    half_t_field = 0.00115
    half_t_med = 0.00140

    def add_face_side(z_sign: float) -> None:
        rings_spec = [
            (r_outer, half_t_rim * 0.90),
            (r_rim_in, half_t_rim),
            (r_field, half_t_field),
            (r_med, half_t_med),
            (0.0025, half_t_med * 1.03),
        ]
        rings = []
        for rad, hz in rings_spec:
            ring = []
            for i in range(n_seg):
                ang = (i / n_seg) * math.tau
                v = bm.verts.new(Vector((math.cos(ang) * rad, math.sin(ang) * rad, z_sign * hz)))
                ring.append(v)
            rings.append(ring)

        c_vert = bm.verts.new(Vector((0.0, 0.0, z_sign * half_t_med * 1.04)))
        for r_idx in range(len(rings) - 1):
            a = rings[r_idx]
            b = rings[r_idx + 1]
            for i in range(n_seg):
                j = (i + 1) % n_seg
                quad = (a[i], a[j], b[j], b[i]) if z_sign > 0 else (a[i], b[i], b[j], a[j])
                f = bm.faces.new(quad)
                f.material_index = 0
                f.smooth = True
        inner = rings[-1]
        for i in range(n_seg):
            j = (i + 1) % n_seg
            tri = (c_vert, inner[i], inner[j]) if z_sign > 0 else (c_vert, inner[j], inner[i])
            f = bm.faces.new(tri)
            f.material_index = 0
            f.smooth = True

    add_face_side(1.0)
    add_face_side(-1.0)

    # Canto estriado (milled edge)
    top_edge = []
    bot_edge = []
    for i in range(n_seg * 2):
        ang = (i / (n_seg * 2)) * math.tau
        rad = r_outer + (0.00028 if i % 2 == 0 else -0.00018)
        top_edge.append(bm.verts.new(Vector((math.cos(ang) * rad, math.sin(ang) * rad, half_t_rim * 0.88))))
        bot_edge.append(bm.verts.new(Vector((math.cos(ang) * rad, math.sin(ang) * rad, -half_t_rim * 0.88))))
    for i in range(len(top_edge)):
        j = (i + 1) % len(top_edge)
        f = bm.faces.new((bot_edge[i], bot_edge[j], top_edge[j], top_edge[i]))
        f.material_index = 1
        f.smooth = False

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Proyeccion UV planar desde XY para el relieve de anverso/reverso
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            u = co.x / (r_outer * 2.0) + 0.5
            v = co.y / (r_outer * 2.0) + 0.5
            loop[uv_layer].uv = (u, v)

    me = bpy.data.meshes.new("MonedaRaqueros")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_face)
    me.materials.append(mat_edge)

    obj = bpy.data.objects.new("MonedaRaqueros", me)
    bpy.context.scene.collection.objects.link(obj)

    # Marcadores de agarre: Grip_Hand (centro en palma) y Grip_Teeth (borde trasero entre dientes)
    grip_hand = bpy.data.objects.new("Grip_Hand", None)
    grip_hand.empty_display_type = "PLAIN_AXES"
    grip_hand.empty_display_size = 0.012
    grip_hand.parent = obj
    grip_hand.location = Vector((0.0, 0.0, 0.0))
    bpy.context.scene.collection.objects.link(grip_hand)

    grip_teeth = bpy.data.objects.new("Grip_Teeth", None)
    grip_teeth.empty_display_type = "PLAIN_AXES"
    grip_teeth.empty_display_size = 0.012
    grip_teeth.parent = obj
    # En Socket_Mouth (+Y = adelante en glTF / -Y en Blender): sujetar por el borde y sobresalir adelante
    grip_teeth.location = Vector((0.0, 0.0085, 0.0))
    grip_teeth.rotation_euler = (math.radians(8.0), math.radians(12.0), 0.0)
    bpy.context.scene.collection.objects.link(grip_teeth)

    return obj


# ---------------------------------------------------------------------------
# Papel blanco (envuelto y suelto) y Piedra del fondo
# ---------------------------------------------------------------------------

def _make_simple_mat(name: str, rgba: Tuple[float, float, float, float], roughness: float, metallic: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def _build_paper_wrapped(mat_paper: bpy.types.Material) -> bpy.types.Object:
    """Envoltorio de papel blanco plegado/arrugado (~44x38x14 mm) con doblez superior."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co
        # Aplanar en paquetito rectangular con arrugas organicas
        x = math.copysign(abs(p.x) ** 0.72, p.x) * 0.022
        y = math.copysign(abs(p.y) ** 0.72, p.y) * 0.019
        z = p.z * 0.0068
        # Pliegues y doblez diagonal en la cara superior
        fold = 0.0022 * math.sin(x * 160.0 + y * 90.0) + 0.0014 * math.cos(y * 190.0 - x * 60.0)
        if z > 0.001 and x + y > 0.002:
            z += 0.0024
        v.co = Vector((x, y, z + fold))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("PapelBlancoEnvuelto")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(mat_paper)
    obj = bpy.data.objects.new("PapelBlancoEnvuelto", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _build_paper_loose(mat_paper: bpy.types.Material) -> bpy.types.Object:
    """Hoja blanca suelta arrugada y ligeramente ondulada (~90x68 mm)."""
    bm = bmesh.new()
    nx, ny = 14, 10
    w, h = 0.090, 0.068
    grid = []
    for iy in range(ny):
        row = []
        v_f = iy / (ny - 1) - 0.5
        for ix in range(nx):
            u_f = ix / (nx - 1) - 0.5
            x = u_f * w + 0.003 * math.sin(v_f * 9.0)
            y = v_f * h + 0.002 * math.cos(u_f * 8.0)
            z = (
                0.0055 * math.sin(u_f * 7.5 + v_f * 5.0)
                + 0.0032 * math.cos(u_f * 15.0 - v_f * 12.0)
                + 0.0040 * (u_f * u_f + v_f * v_f)
            )
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    # Dar espesor fino (0.6 mm)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.0007)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("PapelBlancoSuelto")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(mat_paper)
    obj = bpy.data.objects.new("PapelBlancoSuelto", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _build_stone_material() -> bpy.types.Material:
    """Textura albedo PNG 256x256 exportable a glTF/Godot (caliza humeda con verdin superior)."""
    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u = xx / (n - 1)
    v = yy / (n - 1)  # v=0 abajo, v=1 arriba

    rng = np.random.default_rng(1893)
    grain = rng.normal(0.0, 0.04, (n, n)).astype(np.float32)
    grain = (grain + np.roll(grain, 1, 0) + np.roll(grain, -1, 0) + np.roll(grain, 1, 1) + np.roll(grain, -1, 1)) / 5.0

    # Vetas suaves de piedra + verdin concentrado en la parte superior (v > 0.55)
    bands = 0.5 + 0.5 * np.sin(u * math.tau * 3.0 + np.sin(v * math.tau * 2.0) * 1.6)
    moss_noise = 0.5 + 0.5 * np.cos(u * math.tau * 5.0 - v * 9.0) * np.sin(u * math.tau * 2.0 + v * 7.0)
    moss_mask = np.clip((v - 0.50) / 0.35, 0.0, 1.0) * np.clip((moss_noise - 0.30) / 0.50, 0.0, 1.0)
    wet_base = np.clip(1.0 - v / 0.28, 0.0, 1.0)

    stone_col = np.array([0.40, 0.41, 0.38], dtype=np.float32) * (0.90 + 0.14 * bands[..., None] + grain[..., None])
    moss_col = np.array([0.22, 0.30, 0.20], dtype=np.float32)
    rgb = stone_col * (1.0 - moss_mask[..., None] * 0.85) + moss_col * (moss_mask[..., None] * 0.85)
    rgb = rgb * (1.0 - 0.24 * wet_base[..., None])
    rgba = np.concatenate([np.clip(rgb, 0.0, 1.0), np.ones((n, n, 1), dtype=np.float32)], axis=-1)

    img_stone = _save_np_image_to_blender("piedra_albedo", rgba, "sRGB")
    mat = bpy.data.materials.new(name="mat_piedra_fondo")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img_stone
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.76
    return mat


def _build_stone(mat_stone: bpy.types.Material) -> bpy.types.Object:
    """Piedra de fondo marino (~0.42x0.30x0.22 m) con base plana en Z=0 y UV esferica limpia."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        facet = (
            1.0
            + 0.14 * math.sin(p.x * 3.8 + 0.6) * math.cos(p.y * 3.2)
            + 0.09 * math.cos(p.z * 4.5 - p.x * 2.2)
            + 0.05 * math.sin((p.x + p.y + p.z) * 7.0)
        )
        x = p.x * 0.21 * facet
        y = p.y * 0.15 * facet
        z = p.z * 0.125 * facet + 0.108
        if z < 0.006:
            z = max(0.0, z * 0.2)
        v.co = Vector((x, y, z))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 0
        for loop in f.loops:
            co = loop.vert.co
            u = (math.atan2(co.y, co.x) / math.tau) + 0.5
            v_uv = max(0.0, min(1.0, co.z / 0.23))
            loop[uv_layer].uv = (u, v_uv)

    me = bpy.data.meshes.new("PiedraFondo")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(mat_stone)
    obj = bpy.data.objects.new("PiedraFondo", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _export_single(objs: Tuple[bpy.types.Object, ...], out_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )


def build_all_props() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mat_coin = _build_coin_material()
    mat_coin_edge = _make_simple_mat("mat_moneda_canto", (0.58, 0.42, 0.22, 1.0), roughness=0.38, metallic=0.88)
    mat_paper = _make_simple_mat("mat_papel_blanco", (0.93, 0.91, 0.86, 1.0), roughness=0.92, metallic=0.0)
    mat_stone = _build_stone_material()

    coin = _build_coin_object(mat_coin, mat_coin_edge)
    paper_wrap = _build_paper_wrapped(mat_paper)
    paper_loose = _build_paper_loose(mat_paper)
    stone = _build_stone(mat_stone)

    # Separarlos en el .blend para edicion comoda, exportando cada uno centrado en su propio origen
    paper_wrap.location = Vector((0.10, 0.0, 0.0))
    paper_loose.location = Vector((0.24, 0.0, 0.0))
    stone.location = Vector((0.60, 0.0, 0.0))

    blend_dir = PACK_DIR / "blend"
    blend_dir.mkdir(parents=True, exist_ok=True)
    blend_path = blend_dir / "props_raqueros.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Exportar cada objeto centrado en (0,0,0)
    coin_children = tuple(c for c in coin.children)
    _export_single((coin,) + coin_children, OBJ_OUT_DIR / "moneda_raqueros.glb")

    for ob, fname in (
        (paper_wrap, "papel_blanco_envuelto.glb"),
        (paper_loose, "papel_blanco_suelto.glb"),
        (stone, "piedra_fondo.glb"),
    ):
        saved_loc = ob.location.copy()
        ob.location = Vector((0.0, 0.0, 0.0))
        _export_single((ob,), OBJ_OUT_DIR / fname)
        ob.location = saved_loc

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"OK props: blend={blend_path} out_dir={OBJ_OUT_DIR}")


if __name__ == "__main__":
    build_all_props()
