"""Generador procedural en Blender 5.0 de las bases reutilizables (adulto y nino).

Crea mallas estilizadas, expresivas y modulares con:
  - Proporciones propias por edad (no escalado uniforme)
  - Esqueleto compatible con SkeletonProfileHumanoid + sockets
  - Shape keys de silueta, rasgos faciales, expresiones y ajuste bajo ropa
  - Vestuario actual y de epoca (Santander s. XIX / Los Raqueros) skinned al mismo esqueleto
  - Peinados y gorros intercambiables emparentados al hueso Head
  - 6 animaciones base editables (peso_pie_a_pie, caminar_pasos, coger_y_mostrar y poses)

Uso:
  blender --background --python build_character_base.py -- --base adulto
  blender --background --python build_character_base.py -- --base nino
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PACK_DIR = SCRIPT_DIR.parent
REPO_ROOT = PACK_DIR.parents[2]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import common_rig as rig  # noqa: E402


# ---------------------------------------------------------------------------
# Materiales estilizados (limpios, mate/satinado, compatibles con tinte Godot)
# ---------------------------------------------------------------------------

def make_mat(
    name: str,
    rgba: Tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    specular: float = 0.25,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
    return mat


def create_material_library() -> Dict[str, bpy.types.Material]:
    return {
        "piel": make_mat("mat_piel", (0.85, 0.67, 0.54, 1.0), roughness=0.72, specular=0.22),
        "esclerotica": make_mat("mat_ojos_esclerotica", (0.96, 0.96, 0.95, 1.0), roughness=0.32, specular=0.45),
        "iris": make_mat("mat_ojos_iris", (0.24, 0.38, 0.52, 1.0), roughness=0.25, specular=0.50),
        "pupila": make_mat("mat_ojos_pupila", (0.04, 0.04, 0.05, 1.0), roughness=0.18, specular=0.60),
        "cejas": make_mat("mat_cejas", (0.20, 0.14, 0.10, 1.0), roughness=0.84, specular=0.15),
        "boca_interior": make_mat("mat_boca_interior", (0.48, 0.25, 0.23, 1.0), roughness=0.80, specular=0.14),
        "dientes": make_mat("mat_dientes", (0.94, 0.92, 0.87, 1.0), roughness=0.36, specular=0.40),
        "pelo": make_mat("mat_pelo", (0.22, 0.15, 0.10, 1.0), roughness=0.82, specular=0.18),
        "ropa_superior": make_mat("mat_ropa_superior", (0.84, 0.81, 0.74, 1.0), roughness=0.86, specular=0.12),
        "ropa_superior_detalle": make_mat("mat_ropa_superior_detalle", (0.68, 0.65, 0.58, 1.0), roughness=0.88, specular=0.10),
        "ropa_chaqueton": make_mat("mat_ropa_chaqueton", (0.23, 0.25, 0.29, 1.0), roughness=0.90, specular=0.10),
        "cordel_bramante": make_mat("mat_cordel_bramante", (0.64, 0.53, 0.36, 1.0), roughness=0.92, specular=0.08),
        "ropa_inferior": make_mat("mat_ropa_inferior", (0.28, 0.34, 0.42, 1.0), roughness=0.86, specular=0.12),
        "ropa_inferior_detalle": make_mat("mat_ropa_inferior_detalle", (0.38, 0.36, 0.32, 1.0), roughness=0.88, specular=0.10),
        "calzado": make_mat("mat_calzado", (0.24, 0.24, 0.26, 1.0), roughness=0.80, specular=0.18),
        "calzado_suela": make_mat("mat_calzado_suela", (0.82, 0.76, 0.62, 1.0), roughness=0.88, specular=0.10),
        "gorro": make_mat("mat_gorro", (0.18, 0.20, 0.24, 1.0), roughness=0.88, specular=0.10),
        "gorro_detalle": make_mat("mat_gorro_detalle", (0.10, 0.11, 0.13, 1.0), roughness=0.65, specular=0.22),
    }


# ---------------------------------------------------------------------------
# Utilidades BMesh de modelado limpio
# ---------------------------------------------------------------------------

def _new_mesh_obj(name: str, bm: bmesh.types.BMesh, materials: Sequence[bpy.types.Material]) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    for poly in me.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _ring_points(
    center: Vector,
    rx: float,
    ry: float,
    n: int,
    axis_x: Vector = Vector((1.0, 0.0, 0.0)),
    axis_y: Vector = Vector((0.0, 1.0, 0.0)),
    superellipse: float = 2.0,
    front_bulge: float = 1.0,
    back_bulge: float = 1.0,
) -> List[Vector]:
    pts: List[Vector] = []
    for i in range(n):
        ang = (i / n) * math.tau
        ca = math.cos(ang)
        sa = math.sin(ang)
        if superellipse != 2.0:
            ca = math.copysign(abs(ca) ** (2.0 / superellipse), ca)
            sa = math.copysign(abs(sa) ** (2.0 / superellipse), sa)
        ry_eff = ry * (front_bulge if sa < 0.0 else back_bulge)
        pts.append(center + axis_x * (ca * rx) + axis_y * (sa * ry_eff))
    return pts


def _loft_rings(
    bm: bmesh.types.BMesh,
    rings: Sequence[Sequence[Vector]],
    cap_start: bool = True,
    cap_end: bool = True,
    mat_index: int = 0,
) -> List[bmesh.types.BMVert]:
    n = len(rings[0])
    vert_rings: List[List[bmesh.types.BMVert]] = []
    all_verts: List[bmesh.types.BMVert] = []
    for ring in rings:
        vr = [bm.verts.new(co) for co in ring]
        vert_rings.append(vr)
        all_verts.extend(vr)

    for r in range(len(vert_rings) - 1):
        a = vert_rings[r]
        b = vert_rings[r + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat_index

    if cap_start and len(vert_rings) >= 1:
        c0 = sum((v.co for v in vert_rings[0]), Vector((0, 0, 0))) / n
        vc0 = bm.verts.new(c0)
        all_verts.append(vc0)
        a = vert_rings[0]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((vc0, a[j], a[i]))
            f.material_index = mat_index

    if cap_end and len(vert_rings) >= 1:
        c1 = sum((v.co for v in vert_rings[-1]), Vector((0, 0, 0))) / n
        vc1 = bm.verts.new(c1)
        all_verts.append(vc1)
        b = vert_rings[-1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((vc1, b[i], b[j]))
            f.material_index = mat_index

    return all_verts


def _add_uv_sphere_at(
    bm: bmesh.types.BMesh,
    center: Vector,
    radii: Tuple[float, float, float],
    u_seg: int = 12,
    v_seg: int = 8,
    mat_index: int = 0,
    rot: Optional[Matrix] = None,
) -> List[bmesh.types.BMVert]:
    ret = bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    verts = ret["verts"]
    rx, ry, rz = radii
    for v in verts:
        p = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
        if rot is not None:
            p = rot @ p
        v.co = center + p
        for f in v.link_faces:
            f.material_index = mat_index
    return verts


def _frame_axes(tangent: Vector, ref_fwd: Vector = Vector((0.0, -1.0, 0.0))) -> Tuple[Vector, Vector]:
    t = tangent.normalized()
    fwd = ref_fwd - t * ref_fwd.dot(t)
    if fwd.length_squared < 1e-6:
        fwd = Vector((0.0, -1.0, 0.0))
    fwd.normalize()
    side = fwd.cross(t).normalized()
    if side.x < 0 and abs(t.x) < 0.5:
        side = -side
    fwd = t.cross(side).normalized()
    return side, fwd


# ---------------------------------------------------------------------------
# Perfil parametrico del cuerpo (compartido por Cuerpo y todo el Vestuario)
# ---------------------------------------------------------------------------

def _torso_profile(p: rig.CharacterProportions) -> List[Tuple[float, float, float, float, float, float]]:
    """Lista de (z, y_off, rx, ry, superellipse, front_bulge) de pelvis a base cuello."""
    is_child = p.name == "nino"
    chest_bulge = 1.04 if is_child else 1.12
    belly_bulge = 1.15 if is_child else 1.05
    return [
        (p.hip_z - 0.085, 0.008, p.pelvis_rx * 0.42, p.pelvis_ry * 0.62, 2.2, 1.0),
        (p.hip_z - 0.025, 0.006, p.pelvis_rx * 0.94, p.pelvis_ry * 0.96, 2.2, 1.02),
        (p.pelvis_z + 0.015, 0.004, p.pelvis_rx, p.pelvis_ry, 2.2, 1.03),
        (p.spine_z, -0.004, p.waist_rx, p.waist_ry, 2.1, belly_bulge),
        (p.chest_z - 0.04, -0.006, p.waist_rx * 1.08, p.waist_ry * 1.06, 2.2, 1.06),
        (p.chest_z + 0.05, -0.006, p.chest_rx * 0.96, p.chest_ry * 0.98, 2.3, chest_bulge),
        (p.upper_chest_z, -0.004, p.chest_rx, p.chest_ry * 0.96, 2.4, chest_bulge),
        (p.shoulder_z - 0.01, 0.000, p.chest_rx * 0.78, p.chest_ry * 0.80, 2.2, 1.0),
        (p.neck_z - 0.015, 0.004, p.neck_r * 1.25, p.neck_r * 1.15, 2.0, 1.0),
        (p.neck_z + 0.025, 0.006, p.neck_r, p.neck_r * 1.02, 2.0, 1.0),
        (p.head_z - 0.01, 0.005, p.neck_r * 0.98, p.neck_r * 1.02, 2.0, 1.0),
    ]


def _interp_torso_section(p: rig.CharacterProportions, z: float) -> Tuple[float, float, float]:
    """Devuelve (y_off, rx, ry) interpolado del torso a altura z."""
    prof = _torso_profile(p)
    if z <= prof[0][0]:
        return prof[0][1], prof[0][2], prof[0][3]
    if z >= prof[-1][0]:
        return prof[-1][1], prof[-1][2], prof[-1][3]
    for i in range(len(prof) - 1):
        z0, y0, rx0, ry0, _, _ = prof[i]
        z1, y1, rx1, ry1, _, _ = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-6, z1 - z0)
            return y0 + (y1 - y0) * t, rx0 + (rx1 - rx0) * t, ry0 + (ry1 - ry0) * t
    return prof[-1][1], prof[-1][2], prof[-1][3]


def _leg_sections(p: rig.CharacterProportions, sx: float) -> List[Tuple[Vector, float, float]]:
    """Secciones (centro, rx, ry) de cadera a tobillo (incluye 3 loops en rodilla)."""
    layout = rig.compute_bone_layout(p)
    side = "Left" if sx > 0 else "Right"
    hip = layout[f"{side}UpperLeg"][0]
    knee = layout[f"{side}LowerLeg"][0]
    ankle = layout[f"{side}Foot"][0]

    pts: List[Tuple[Vector, float, float]] = []
    # Muslo: 5 anillos (incluye encaje suave dentro de pelvis)
    thigh_specs = [
        (-0.08, p.thigh_top_r * 0.96, p.thigh_top_r * 1.00, Vector((sx * -0.016, 0.0, 0.018))),
        (0.02, p.thigh_top_r * 0.98, p.thigh_top_r * 1.02, Vector((sx * -0.006, 0.0, 0.010))),
        (0.18, p.thigh_top_r * 0.95, p.thigh_top_r * 0.97, Vector((0, 0, 0))),
        (0.46, p.thigh_top_r * 0.84, p.thigh_top_r * 0.86, Vector((0, -0.004, 0))),
        (0.75, p.knee_r * 1.18, p.knee_r * 1.18, Vector((0, -0.005, 0))),
        (0.92, p.knee_r * 1.05, p.knee_r * 1.08, Vector((0, -0.004, 0))),
    ]
    for t, rx, ry, off in thigh_specs:
        pts.append((hip.lerp(knee, t) + off, rx, ry))

    # Rodilla (3 loops densos)
    pts.append((knee + Vector((0, -0.003, 0.018)), p.knee_r * 1.02, p.knee_r * 1.06))
    pts.append((knee + Vector((0, -0.004, 0.0)), p.knee_r, p.knee_r * 1.05))
    pts.append((knee + Vector((0, -0.002, -0.018)), p.knee_r * 0.98, p.knee_r * 1.02))

    # Pantorrilla + tobillo (3 loops tobillo)
    calf_specs = [
        (0.28, p.calf_r * 1.02, p.calf_r * 1.08, Vector((0, 0.008, 0))),
        (0.55, p.calf_r * 0.88, p.calf_r * 0.92, Vector((0, 0.006, 0))),
        (0.84, p.ankle_r * 1.12, p.ankle_r * 1.16, Vector((0, 0.002, 0))),
        (0.95, p.ankle_r * 1.02, p.ankle_r * 1.06, Vector((0, 0, 0))),
        (1.00, p.ankle_r, p.ankle_r * 1.04, Vector((0, 0, 0))),
    ]
    for t, rx, ry, off in calf_specs:
        pts.append((knee.lerp(ankle, t) + off, rx, ry))
    return pts


def _arm_sections(p: rig.CharacterProportions, sx: float) -> List[Tuple[Vector, float, float]]:
    """Secciones (centro, r_side, r_fwd) de deltoides a muneca."""
    layout = rig.compute_bone_layout(p)
    side = "Left" if sx > 0 else "Right"
    sh = layout[f"{side}UpperArm"][0]
    el = layout[f"{side}LowerArm"][0]
    wr = layout[f"{side}Hand"][0]

    pts: List[Tuple[Vector, float, float]] = []
    # Deltoides + brazo (6 loops, encaja dentro del torso)
    ua_specs = [
        (-0.16, p.upper_arm_r * 0.98, p.upper_arm_r * 1.00),
        (-0.04, p.upper_arm_r * 1.06, p.upper_arm_r * 1.06),
        (0.08, p.upper_arm_r * 1.10, p.upper_arm_r * 1.10),
        (0.28, p.upper_arm_r * 0.96, p.upper_arm_r * 0.98),
        (0.60, p.upper_arm_r * 0.88, p.upper_arm_r * 0.90),
        (0.88, p.elbow_r * 1.06, p.elbow_r * 1.06),
    ]
    for t, r1, r2 in ua_specs:
        pts.append((sh + (el - sh) * t, r1, r2))

    # Codo (3 loops)
    el_dir = (el - sh).normalized()
    pts.append((el - el_dir * 0.015, p.elbow_r * 1.02, p.elbow_r * 1.02))
    pts.append((el, p.elbow_r, p.elbow_r * 0.98))
    pts.append((el + (wr - el).normalized() * 0.015, p.elbow_r * 1.02, p.elbow_r * 1.00))

    # Antebrazo + muneca (4 loops)
    la_specs = [
        (0.25, p.elbow_r * 1.04, p.elbow_r * 1.00),
        (0.58, p.wrist_r * 1.18, p.wrist_r * 1.12),
        (0.88, p.wrist_r * 1.04, p.wrist_r * 0.94),
        (1.00, p.wrist_r, p.wrist_r * 0.86),
    ]
    for t, r1, r2 in la_specs:
        pts.append((el.lerp(wr, t), r1, r2))
    return pts


# ---------------------------------------------------------------------------
# Construccion de la malla corporal estilizada y expresiva
# ---------------------------------------------------------------------------

def _build_head_and_torso(bm: bmesh.types.BMesh, p: rig.CharacterProportions, mat_idx: Dict[str, int]) -> None:
    """Construye torso continuo + cabeza estilizada con cuencas, nariz, labios y orejas."""
    n_seg = 24
    rings: List[List[Vector]] = []

    # 1. Torso y cuello
    for z, y_off, rx, ry, se, fb in _torso_profile(p):
        rings.append(_ring_points(Vector((0.0, y_off, z)), rx, ry, n_seg, superellipse=se, front_bulge=fb))

    # 2. Cabeza (loft continuo de 24 segmentos desde la barbilla/nuca hasta la coronilla)
    hz = p.head_z
    ht = p.head_top_z
    h_span = ht - hz
    is_child = p.name == "nino"

    # (frac_h, y_off, rx, ry, nose_pull, brow_pull, cheek_pull, mouth_dent)
    head_slices = [
        (0.02, -0.008, p.head_rx * 0.62, p.head_ry * 0.72, 0.0, 0.0, 0.0, 0.0),    # bajo barbilla
        (0.14, -0.014, p.head_rx * 0.84, p.head_ry * 0.92, 0.0, 0.0, 0.06, 0.0),   # mandibula / menton
        (0.27, -0.010, p.head_rx * 0.94, p.head_ry * 0.98, 0.0, 0.0, 0.10, -0.05), # boca / labio inf
        (0.36, -0.010, p.head_rx * 0.97, p.head_ry * 1.00, 0.0, 0.0, 0.12, -0.02), # labio sup
        (0.46, -0.006, p.head_rx * 1.00, p.head_ry * 1.02, 1.0, 0.0, 0.10, 0.0),   # punta nariz / mejillas
        (0.57, -0.004, p.head_rx * 0.99, p.head_ry * 1.02, 0.55, -0.35, 0.04, 0.0),# ojos / cuenca
        (0.68, -0.005, p.head_rx * 0.99, p.head_ry * 1.03, 0.15, 0.50, 0.0, 0.0),  # arco ciliar
        (0.81,  0.002, p.head_rx * 0.94, p.head_ry * 0.99, 0.0, 0.0, 0.0, 0.0),    # frente
        (0.92,  0.008, p.head_rx * 0.74, p.head_ry * 0.80, 0.0, 0.0, 0.0, 0.0),    # coronilla baja
        (0.99,  0.010, p.head_rx * 0.34, p.head_ry * 0.38, 0.0, 0.0, 0.0, 0.0),    # cima craneo
    ]
    nose_scale = 0.026 if is_child else 0.031
    for fh, y_off, rx, ry, nose_p, brow_p, cheek_p, mouth_d in head_slices:
        zc = hz + fh * h_span
        ring: List[Vector] = []
        for i in range(n_seg):
            ang = (i / n_seg) * math.tau
            ca = math.cos(ang)
            sa = math.sin(ang)  # sa = -1 es frente exacto (-Y)
            x = ca * rx
            y = y_off + sa * ry

            # Mejillas redondeadas y barbilla suave
            if sa < -0.15:
                front_center = max(0.0, -sa) ** 3.0
                # Nariz estilizada en centro
                nose_mask = math.exp(-((ca * 3.8) ** 2)) * max(0.0, -sa)
                y -= nose_p * nose_scale * nose_mask
                # Cuencas oculares a izq/der de la nariz (mas marcadas para alojar ojos visibles)
                eye_align = math.exp(-(((abs(ca) - 0.36) * 5.2) ** 2)) * max(0.0, -sa)
                if brow_p < 0:
                    y -= brow_p * 0.028 * eye_align
                elif brow_p > 0:
                    y -= brow_p * 0.009 * (eye_align + nose_mask * 0.5)
                # Mejillas
                cheek_mask = math.exp(-(((abs(ca) - 0.58) * 3.2) ** 2)) * max(0.0, -sa)
                x += math.copysign(cheek_p * 0.008 * cheek_mask, ca)
                y -= cheek_p * 0.006 * cheek_mask
                # Hendidura de boca mas definida hacia adentro
                if mouth_d < 0:
                    mouth_mask = math.exp(-((ca * 3.6) ** 2)) * max(0.0, -sa)
                    y -= mouth_d * 0.30 * mouth_mask
                # Definicion suave de barbilla en adulto
                if fh < 0.22 and not is_child:
                    y -= 0.008 * front_center

            ring.append(Vector((x, y, zc)))
        rings.append(ring)

    _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=mat_idx["piel"])

    # 3. Orejas estilizadas (esferoides inclinados a ambos lados de la cabeza)
    ear_z = p.eye_z - 0.025
    ear_y = 0.005
    ear_rx = 0.013 if is_child else 0.014
    ear_ry = 0.018 if is_child else 0.020
    ear_rz = 0.026 if is_child else 0.028
    for sx in (1.0, -1.0):
        rot = Matrix.Rotation(math.radians(sx * -14.0), 3, "Z") @ Matrix.Rotation(math.radians(-8.0), 3, "X")
        _add_uv_sphere_at(
            bm,
            Vector((sx * (p.head_rx * 0.96), ear_y, ear_z)),
            (ear_rx, ear_ry, ear_rz),
            u_seg=10,
            v_seg=6,
            mat_index=mat_idx["piel"],
            rot=rot,
        )


def _build_face_details(bm: bmesh.types.BMesh, p: rig.CharacterProportions, mat_idx: Dict[str, int]) -> Dict[str, List[int]]:
    """Anade ojos (esclerotica/iris/pupila), parpados, cejas, boca interior y dientes.

    Devuelve indices de vertices por parte para asignar pesos exactos (LeftEye/RightEye/Jaw/Head).
    """
    is_child = p.name == "nino"
    part_verts: Dict[str, List[int]] = {"left_eye": [], "right_eye": [], "jaw": [], "head": []}

    eye_r = 0.0150 if is_child else 0.0140
    iris_r = eye_r * 0.58
    pupil_r = eye_r * 0.30
    # Posicionar ojos y cejas sobre la superficie frontal real de la cara (-head_ry * 0.98)
    face_front_y = -p.head_ry * 1.04

    for side, sx in (("left_eye", 1.0), ("right_eye", -1.0)):
        ec = Vector((sx * p.eye_x, face_front_y + 0.004, p.eye_z))
        # Esclerotica
        vs = _add_uv_sphere_at(bm, ec, (eye_r, eye_r * 0.78, eye_r), u_seg=12, v_seg=8, mat_index=mat_idx["esclerotica"])
        part_verts[side].extend(v.index for v in vs)
        # Iris ligeramente saliente al frente
        vi = _add_uv_sphere_at(
            bm,
            ec + Vector((0.0, -eye_r * 0.48, 0.0)),
            (iris_r, eye_r * 0.42, iris_r),
            u_seg=12,
            v_seg=6,
            mat_index=mat_idx["iris"],
        )
        part_verts[side].extend(v.index for v in vi)
        # Pupila
        vp = _add_uv_sphere_at(
            bm,
            ec + Vector((0.0, -eye_r * 0.76, 0.0)),
            (pupil_r, eye_r * 0.24, pupil_r),
            u_seg=10,
            v_seg=6,
            mat_index=mat_idx["pupila"],
        )
        part_verts[side].extend(v.index for v in vp)

        # Cejas estilizadas (arco limpio sobre la cuenca, bien visible)
        brow_rings = []
        brow_w = 0.020 if is_child else 0.023
        brow_h = 0.0048 if is_child else 0.0058
        for k in range(5):
            u = k / 4.0
            bx = sx * (p.eye_x - brow_w * 0.42 + brow_w * 0.95 * u)
            bz = p.eye_z + eye_r * 1.48 + math.sin(u * math.pi) * 0.005
            by = face_front_y - 0.009 + (u ** 2) * 0.011
            brow_rings.append(
                _ring_points(Vector((bx, by, bz)), brow_h * 0.65, brow_h, 6, axis_x=Vector((0, 1, 0)), axis_y=Vector((0, 0, 1)))
            )
        vb = _loft_rings(bm, brow_rings, cap_start=True, cap_end=True, mat_index=mat_idx["cejas"])
        part_verts["head"].extend(v.index for v in vb)

    # Cavidad bucal sutil metida en la hendidura labial + dientes interiores
    mouth_front_y = -p.head_ry * 1.015
    mouth_c = Vector((0.0, mouth_front_y + 0.004, p.mouth_z))
    vcav = _add_uv_sphere_at(bm, mouth_c, (0.017, 0.008, 0.0032), u_seg=10, v_seg=6, mat_index=mat_idx["boca_interior"])
    part_verts["head"].extend(v.index for v in vcav)

    # Arco dental superior (Head) e inferior (Jaw) ligeramente detras de los labios
    for tag, z_off, bone_key in (("upper", 0.0024, "head"), ("lower", -0.0026, "jaw")):
        tooth_rings = []
        for k in range(5):
            u = (k / 4.0) * 2.0 - 1.0
            tx = u * 0.014
            ty = mouth_front_y + 0.003 + (u * u) * 0.007
            tz = p.mouth_z + z_off
            tooth_rings.append(
                _ring_points(Vector((tx, ty, tz)), 0.0028, 0.0028, 6, axis_x=Vector((0, 1, 0)), axis_y=Vector((0, 0, 1)))
            )
        vt = _loft_rings(bm, tooth_rings, cap_start=True, cap_end=True, mat_index=mat_idx["dientes"])
        part_verts[bone_key].extend(v.index for v in vt)

    return part_verts


def _build_limbs_and_hands(bm: bmesh.types.BMesh, p: rig.CharacterProportions, mat_idx: Dict[str, int]) -> None:
    """Construye piernas con pies planos en Z=0, brazos y manos de 5 dedos articulados."""
    layout = rig.compute_bone_layout(p)
    skin_m = mat_idx["piel"]

    # Piernas y pies
    for sx in (1.0, -1.0):
        sections = _leg_sections(p, sx)
        rings: List[List[Vector]] = []
        for idx, (ctr, rx, ry) in enumerate(sections):
            if idx < len(sections) - 1:
                tan = sections[idx + 1][0] - ctr
            else:
                tan = ctr - sections[idx - 1][0]
            ax_x, ax_y = _frame_axes(tan, Vector((0.0, -1.0, 0.0)))
            if ax_x.x < 0:
                ax_x = -ax_x
            rings.append(_ring_points(ctr, rx, ry, 14, axis_x=ax_x, axis_y=ax_y))
        _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=skin_m)

        # Pie estilizado con planta plana exactamente en Z = 0.0
        side = "Left" if sx > 0 else "Right"
        ankle = layout[f"{side}Foot"][0]
        ball = layout[f"{side}Toes"][0]
        toe = layout[f"{side}Toes"][1]
        fx = ankle.x
        hw = p.foot_width * 0.5

        foot_slices = [
            (p.foot_heel_y, hw * 0.72, p.ankle_z * 0.88),
            (ankle.y, hw * 0.86, p.ankle_z * 1.05),
            ((ankle.y + ball.y) * 0.5, hw * 0.94, p.ankle_z * 0.74),
            (ball.y, hw * 1.00, p.ankle_z * 0.48),
            ((ball.y + toe.y) * 0.5, hw * 0.90, p.ankle_z * 0.36),
            (toe.y - 0.012, hw * 0.60, p.ankle_z * 0.24),
        ]
        f_rings: List[List[Vector]] = []
        n_f = 12
        for fy, fhw, fh in foot_slices:
            ring: List[Vector] = []
            for i in range(n_f):
                ang = (i / n_f) * math.tau
                ca = math.cos(ang)
                sa = math.sin(ang)
                # Mitad inferior plana en Z = 0.0, mitad superior abombada en empeine
                z = 0.0 if sa <= 0.0 else (sa ** 0.75) * fh
                if sa < 0.0:
                    z = max(0.0, 0.002 + sa * 0.002)  # apoya plano a Z = 0.000..0.002
                ring.append(Vector((fx + ca * fhw, fy, z)))
            f_rings.append(ring)
        _loft_rings(bm, f_rings, cap_start=True, cap_end=True, mat_index=skin_m)

    # Brazos, palmas y 5 dedos por lado
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        arm_secs = _arm_sections(p, sx)
        arm_rings: List[List[Vector]] = []
        for idx, (ctr, r1, r2) in enumerate(arm_secs):
            tan = (arm_secs[idx + 1][0] - ctr) if idx < len(arm_secs) - 1 else (ctr - arm_secs[idx - 1][0])
            ax_x, ax_y = _frame_axes(tan, Vector((0.0, -1.0, 0.0)))
            arm_rings.append(_ring_points(ctr, r1, r2, 12, axis_x=ax_x, axis_y=ax_y))
        _loft_rings(bm, arm_rings, cap_start=True, cap_end=True, mat_index=skin_m)

        # Palma de la mano (desde wrist hasta base de dedos)
        hand_h, hand_t, _, palm_norm = layout[f"{side}Hand"]
        hand_axis = (hand_t - hand_h).normalized()
        palm_side = palm_norm.cross(hand_axis).normalized()
        if palm_side.y > 0:
            palm_side = -palm_side

        palm_rings = []
        palm_slices = [
            (0.00, p.wrist_r * 1.02, p.wrist_r * 0.80),
            (0.35, p.hand_width * 0.44, p.hand_width * 0.17),
            (0.75, p.hand_width * 0.48, p.hand_width * 0.16),
            (1.04, p.hand_width * 0.45, p.hand_width * 0.14),
        ]
        for t, pw, pt in palm_slices:
            c = hand_h + hand_axis * (p.hand_len * 0.52 * t)
            palm_rings.append(_ring_points(c, pw, pt, 12, axis_x=palm_side, axis_y=palm_norm, superellipse=2.6))
        _loft_rings(bm, palm_rings, cap_start=True, cap_end=True, mat_index=skin_m)

        # 5 dedos estilizados con puntas redondeadas
        finger_defs = [
            ("Thumb", ("ThumbMetacarpal", "ThumbProximal", "ThumbDistal"), p.hand_width * 0.145),
            ("Index", ("IndexProximal", "IndexIntermediate", "IndexDistal"), p.hand_width * 0.128),
            ("Middle", ("MiddleProximal", "MiddleIntermediate", "MiddleDistal"), p.hand_width * 0.130),
            ("Ring", ("RingProximal", "RingIntermediate", "RingDistal"), p.hand_width * 0.122),
            ("Little", ("LittleProximal", "LittleIntermediate", "LittleDistal"), p.hand_width * 0.108),
        ]
        for fname, seg_names, base_r in finger_defs:
            f_rings: List[List[Vector]] = []
            for seg_i, sname in enumerate(seg_names):
                bh, bt, _, _ = layout[f"{side}{sname}"]
                seg_dir = (bt - bh).normalized()
                ax_x, ax_y = _frame_axes(seg_dir, palm_norm)
                r_start = base_r * (1.0 - seg_i * 0.10)
                r_end = base_r * (0.94 - seg_i * 0.12)
                if seg_i == 0:
                    f_rings.append(_ring_points(bh - seg_dir * 0.005, r_start * 1.08, r_start * 0.98, 8, axis_x=ax_x, axis_y=ax_y))
                f_rings.append(_ring_points(bh.lerp(bt, 0.55), (r_start + r_end) * 0.5, (r_start + r_end) * 0.48, 8, axis_x=ax_x, axis_y=ax_y))
                if seg_i == len(seg_names) - 1:
                    f_rings.append(_ring_points(bt - seg_dir * 0.002, r_end * 0.92, r_end * 0.88, 8, axis_x=ax_x, axis_y=ax_y))
                    f_rings.append(_ring_points(bt + seg_dir * 0.002, r_end * 0.58, r_end * 0.55, 8, axis_x=ax_x, axis_y=ax_y))
                else:
                    f_rings.append(_ring_points(bt, r_end, r_end * 0.95, 8, axis_x=ax_x, axis_y=ax_y))
            _loft_rings(bm, f_rings, cap_start=True, cap_end=True, mat_index=skin_m)


# ---------------------------------------------------------------------------
# Shape Keys (silueta, rasgos faciales, expresiones y ajuste bajo ropa)
# ---------------------------------------------------------------------------

def _deform_silhouette(co: Vector, p: rig.CharacterProportions, key: str) -> Vector:
    """Deformacion analitica compartida entre Cuerpo y todas las prendas de vestir."""
    x, y, z = co.x, co.y, co.z
    out = co.copy()

    # Evitar deformar pies/suela en Z=0 o cabeza
    in_torso = (p.hip_z - 0.10) <= z <= p.neck_z
    in_legs = z < p.hip_z and z > p.ankle_z
    # Para brazo solo si no es cuello/cabeza
    in_arm = z > p.chest_z - 0.04 and abs(x) > p.chest_rx * 0.92 and z < p.neck_z

    if key == "silueta_delgada":
        if in_torso and not in_arm:
            s = 0.87 if z < p.upper_chest_z else 0.92
            out.x *= s
            out.y *= 0.88
        elif in_legs:
            cx = (1.0 if x >= 0 else -1.0) * p.hip_x * 0.95
            out.x = cx + (x - cx) * 0.87
            out.y *= 0.88
        elif in_arm:
            out.z -= 0.004 * (abs(x) - p.chest_rx)
    elif key == "silueta_robusta":
        if in_torso and not in_arm:
            belly = math.exp(-(((z - p.spine_z) / 0.18) ** 2))
            out.x *= 1.13 + 0.07 * belly
            out.y *= 1.14 + 0.14 * belly
            if y < 0.0:
                out.y -= 0.022 * belly
        elif in_legs:
            cx = (1.0 if x >= 0 else -1.0) * p.hip_x * 0.95
            out.x = cx + (x - cx) * 1.15
            out.y *= 1.14
    elif key == "silueta_hombros_anchos":
        if z > p.chest_z and z < p.neck_z + 0.03:
            w = max(0.0, min(1.0, (z - p.chest_z) / max(0.05, p.shoulder_z - p.chest_z)))
            if abs(x) > 0.04:
                out.x += math.copysign(0.024 * w, x)
            out.y *= 1.0 + 0.04 * w
    elif key == "silueta_cadera_suave":
        hip_band = math.exp(-(((z - p.pelvis_z) / 0.11) ** 2))
        if hip_band > 0.02 and not in_arm:
            out.x *= 1.0 + 0.11 * hip_band
            if y > 0.0:
                out.y += 0.012 * hip_band
    return out


def _apply_body_shape_keys(body_obj: bpy.types.Object, p: rig.CharacterProportions) -> None:
    me = body_obj.data
    body_obj.shape_key_add(name="Basis")
    base_cos = [v.co.copy() for v in me.vertices]

    # 1) Siluetas compartidas
    for sk_name in ("silueta_delgada", "silueta_robusta", "silueta_hombros_anchos", "silueta_cadera_suave"):
        sk = body_obj.shape_key_add(name=sk_name)
        for i, co in enumerate(base_cos):
            sk.data[i].co = _deform_silhouette(co, p, sk_name)

    # 2) Rasgos faciales y expresiones
    hz = p.head_z
    ht = p.head_top_z
    is_child = p.name == "nino"

    def add_face_key(name: str, fn: Callable[[Vector, int], Vector]) -> None:
        sk = body_obj.shape_key_add(name=name)
        for i, co in enumerate(base_cos):
            sk.data[i].co = fn(co, i)

    # Indices de materiales del rostro para excluir ojos de deformaciones de nariz/mejillas
    eye_mats = {i for i, m in enumerate(me.materials) if m and m.name in ("mat_ojos_esclerotica", "mat_ojos_iris", "mat_ojos_pupila")}
    vert_is_eye = [False] * len(base_cos)
    for poly in me.polygons:
        if poly.material_index in eye_mats:
            for vi in poly.vertices:
                vert_is_eye[vi] = True

    def head_mask(co: Vector) -> float:
        if co.z < hz:
            return 0.0
        return min(1.0, (co.z - hz) / 0.04)

    add_face_key("cara_ancha", lambda co, i: co + Vector((co.x * 0.11 * head_mask(co), 0.0, 0.0)) if not vert_is_eye[i] else co)
    add_face_key("cara_alargada", lambda co, i: co + Vector((-co.x * 0.05 * head_mask(co), 0.0, (co.z - p.eye_z) * 0.08 * head_mask(co))) if not vert_is_eye[i] else co)

    def _nose_fn(co: Vector, i: int, dy: float, dz: float) -> Vector:
        if vert_is_eye[i] or co.y > -0.06:
            return co
        w = math.exp(-(((co.x) / 0.022) ** 2)) * math.exp(-(((co.z - (p.mouth_z + 0.028)) / 0.022) ** 2))
        return co + Vector((0.0, dy * w, dz * w))

    add_face_key("nariz_respingona", lambda co, i: _nose_fn(co, i, -0.005, 0.007))
    add_face_key("nariz_prominente", lambda co, i: _nose_fn(co, i, -0.011, -0.003))

    def _brows_fn(co: Vector, i: int, scale_z: float) -> Vector:
        if vert_is_eye[i] or co.y > -0.06:
            return co
        w = math.exp(-(((co.z - (p.eye_z + 0.020)) / 0.014) ** 2)) * (1.0 if abs(co.x) > 0.008 else 0.4)
        return co + Vector((0.0, -0.004 * w, scale_z * w))

    add_face_key("cejas_marcadas", lambda co, i: _brows_fn(co, i, 0.004))

    def _cheeks_fn(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.02:
            return co
        w = math.exp(-(((abs(co.x) - 0.048) / 0.022) ** 2)) * math.exp(-(((co.z - (p.mouth_z + 0.016)) / 0.024) ** 2))
        return co + Vector((math.copysign(0.009 * w, co.x), -0.007 * w, 0.0))

    add_face_key("mejillas_llenas", _cheeks_fn)

    # Expresiones
    def _smile(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.05:
            return co
        corner = math.exp(-(((abs(co.x) - 0.024) / 0.014) ** 2)) * math.exp(-(((co.z - p.mouth_z) / 0.014) ** 2))
        cheek = math.exp(-(((abs(co.x) - 0.038) / 0.020) ** 2)) * math.exp(-(((co.z - (p.mouth_z + 0.020)) / 0.018) ** 2))
        return co + Vector((math.copysign(0.005 * corner, co.x), 0.004 * corner - 0.004 * cheek, 0.007 * corner + 0.004 * cheek))

    def _frown(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.05:
            return co
        brow_in = math.exp(-(((abs(co.x) - 0.014) / 0.015) ** 2)) * math.exp(-(((co.z - (p.eye_z + 0.022)) / 0.014) ** 2))
        corner = math.exp(-(((abs(co.x) - 0.022) / 0.014) ** 2)) * math.exp(-(((co.z - p.mouth_z) / 0.012) ** 2))
        return co + Vector((0.0, -0.003 * brow_in, -0.007 * brow_in - 0.005 * corner))

    def _surprise(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.05:
            return co
        brow = math.exp(-(((co.z - (p.eye_z + 0.022)) / 0.015) ** 2))
        lower_lip = math.exp(-((co.x / 0.020) ** 2)) * math.exp(-(((co.z - (p.mouth_z - 0.008)) / 0.012) ** 2))
        return co + Vector((0.0, 0.002 * lower_lip, 0.008 * brow - 0.009 * lower_lip))

    def _blink(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.06:
            return co
        lid = math.exp(-(((abs(co.x) - p.eye_x) / 0.016) ** 2)) * math.exp(-(((co.z - (p.eye_z + 0.010)) / 0.010) ** 2))
        return co + Vector((0.0, -0.006 * lid, -0.012 * lid))

    def _open_mouth(co: Vector, i: int, drop_z: float) -> Vector:
        if vert_is_eye[i] or co.y > -0.02:
            return co
        if co.z < p.mouth_z + 0.002 and co.z > hz - 0.01:
            w = math.exp(-((co.x / 0.036) ** 2)) * max(0.0, min(1.0, (p.mouth_z + 0.002 - co.z) / 0.020))
            return co + Vector((0.0, 0.004 * w, drop_z * w))
        return co

    def _bite_coin(co: Vector, i: int) -> Vector:
        if vert_is_eye[i] or co.y > -0.04:
            return co
        # Retrae ligeramente labios para mostrar dientes mordiendo la moneda
        upper = math.exp(-((co.x / 0.026) ** 2)) * math.exp(-(((co.z - (p.mouth_z + 0.006)) / 0.008) ** 2))
        lower = math.exp(-((co.x / 0.026) ** 2)) * math.exp(-(((co.z - (p.mouth_z - 0.007)) / 0.008) ** 2))
        return co + Vector((0.0, 0.004 * (upper + lower), 0.004 * upper - 0.006 * lower))

    add_face_key("expr_sonrisa", _smile)
    add_face_key("expr_ceno", _frown)
    add_face_key("expr_sorpresa", _surprise)
    add_face_key("expr_parpadeo", _blink)
    add_face_key("expr_boca_abierta", lambda co, i: _open_mouth(co, i, -0.014 if is_child else -0.016))
    add_face_key("expr_morder_moneda", _bite_coin)

    # 3) Ajuste bajo ropa para evitar poke-through al doblar fuerte
    def _hide_torso(co: Vector, i: int) -> Vector:
        if p.hip_z + 0.01 < co.z < p.neck_z - 0.02 and abs(co.x) < p.shoulder_x + 0.045:
            # Retraer deltoides superior dentro de las mangas
            if abs(co.x) > p.chest_rx * 0.85 and co.z > p.upper_chest_z - 0.02:
                return Vector((co.x * 0.90, co.y * 0.86, co.z - 0.014))
            r = math.hypot(co.x, co.y)
            if r > 0.02:
                return Vector((co.x * 0.88, co.y * 0.88, co.z))
        return co

    def _hide_legs(co: Vector, i: int) -> Vector:
        if p.ankle_z + 0.03 < co.z < p.pelvis_z + 0.03:
            if co.z >= p.hip_z - 0.02:
                return Vector((co.x * 0.88, co.y * 0.85, co.z))
            cx = (1.0 if co.x >= 0 else -1.0) * p.hip_x * 0.95
            shrink = 0.78 if abs(co.z - p.knee_z) < 0.08 else 0.83
            return Vector((cx + (co.x - cx) * shrink, co.y * shrink, co.z))
        return co

    add_face_key("ocultar_torso_bajo_ropa", _hide_torso)
    add_face_key("ocultar_piernas_bajo_ropa", _hide_legs)


def _apply_garment_silhouette_keys(garment_obj: bpy.types.Object, p: rig.CharacterProportions) -> None:
    me = garment_obj.data
    garment_obj.shape_key_add(name="Basis")
    base_cos = [v.co.copy() for v in me.vertices]
    for sk_name in ("silueta_delgada", "silueta_robusta", "silueta_hombros_anchos", "silueta_cadera_suave"):
        sk = garment_obj.shape_key_add(name=sk_name)
        for i, co in enumerate(base_cos):
            sk.data[i].co = _deform_silhouette(co, p, sk_name)


# ---------------------------------------------------------------------------
# Vestuario intercambiable (Epoca s. XIX + Actual)
# ---------------------------------------------------------------------------

def _build_top_garment(
    name: str,
    p: rig.CharacterProportions,
    mats: Dict[str, bpy.types.Material],
    sleeve_frac: float,
    ease: float,
    hem_z: float,
    collar_type: str,
    has_hood: bool = False,
    has_cord_belt: bool = False,
    has_rolled_cuff: bool = False,
    open_front: bool = False,
    main_mat_key: str = "ropa_superior",
    detail_mat_key: str = "ropa_superior_detalle",
) -> bpy.types.Object:
    """Construye una prenda superior completa (cuerpo + mangas + cuello/detalles)."""
    bm = bmesh.new()
    m_main = 0
    m_det = 1
    m_belt = 2

    # 1. Cuerpo de la prenda
    n_seg = 24
    z_samples = [
        hem_z,
        hem_z + 0.03,
        p.spine_z,
        p.chest_z - 0.03,
        p.chest_z + 0.05,
        p.upper_chest_z,
        p.shoulder_z - 0.005,
        p.neck_z - 0.005,
    ]
    rings: List[List[Vector]] = []
    for zi, z in enumerate(z_samples):
        y_off, rx, ry = _interp_torso_section(p, z)
        # Holgura mayor en cintura, bajo (sobre falda) y hombros
        extra = ease + (0.014 if zi <= 1 else 0.0)
        if z >= p.upper_chest_z - 0.02:
            rx += 0.020
            ry += 0.004
        ring = _ring_points(Vector((0.0, y_off, z)), rx + extra, ry + extra, n_seg, superellipse=2.2)
        if open_front and zi >= 1:
            # Sutil hendidura frontal en V para solapa de chaqueton / camisa abierta
            for idx_pt, pt in enumerate(ring):
                if pt.y < y_off - (ry + extra) * 0.72 and abs(pt.x) < 0.025:
                    pt.y += 0.008
        rings.append(ring)
    _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=m_main)

    # Cuello / solapa / capucha
    if collar_type == "cuello_camisa":
        _, rx_n, ry_n = _interp_torso_section(p, p.neck_z)
        col_rings = [
            _ring_points(Vector((0, 0.002, p.neck_z - 0.015)), rx_n + ease + 0.010, ry_n + ease + 0.008, 16),
            _ring_points(Vector((0, 0.005, p.neck_z + 0.022)), rx_n + ease + 0.016, ry_n + ease + 0.012, 16),
        ]
        _loft_rings(bm, col_rings, cap_start=False, cap_end=True, mat_index=m_det)
    elif collar_type == "solapa_chaqueton":
        for sx in (1.0, -1.0):
            lapel_rings = [
                _ring_points(Vector((sx * 0.022, -p.chest_ry - ease - 0.004, p.chest_z + 0.04)), 0.016, 0.008, 6),
                _ring_points(Vector((sx * 0.045, -p.chest_ry - ease - 0.006, p.upper_chest_z + 0.02)), 0.022, 0.010, 6),
                _ring_points(Vector((sx * 0.042, -p.neck_r - ease - 0.006, p.neck_z + 0.025)), 0.018, 0.010, 6),
            ]
            _loft_rings(bm, lapel_rings, cap_start=True, cap_end=True, mat_index=m_det)

    if has_hood:
        # Capucha caida sobre la espalda alta
        hood_c = Vector((0.0, p.chest_ry + ease + 0.035, p.upper_chest_z + 0.04))
        _add_uv_sphere_at(bm, hood_c, (p.neck_r * 1.9, 0.055, 0.075), u_seg=12, v_seg=8, mat_index=m_det)

    if has_cord_belt:
        # Bramante / cordel atado en la cintura del chaqueton (Sotileza Cap. II)
        y_w, rx_w, ry_w = _interp_torso_section(p, p.spine_z)
        belt_r = 0.0085
        n_b = 28
        for z_off in (-0.004, 0.006):
            ring_belt = []
            for i in range(n_b):
                ang = (i / n_b) * math.tau
                ca = math.cos(ang)
                sa = math.sin(ang)
                # Doble vuelta alrededor del chaqueton
                c_pt = Vector((ca * (rx_w + ease + 0.006), y_w + sa * (ry_w + ease + 0.006), p.spine_z + z_off))
                ring_belt.append(c_pt)
            # Tubo alrededor del anillo
            tube_rings = []
            for i in range(n_b):
                p_prev = ring_belt[(i - 1) % n_b]
                p_next = ring_belt[(i + 1) % n_b]
                tan = (p_next - p_prev).normalized()
                out_v = Vector((ring_belt[i].x, ring_belt[i].y, 0.0)).normalized()
                up_v = tan.cross(out_v).normalized()
                tube_rings.append(_ring_points(ring_belt[i], belt_r, belt_r, 6, axis_x=out_v, axis_y=up_v))
            # Cerrar bucle
            tube_rings.append(tube_rings[0])
            _loft_rings(bm, tube_rings, cap_start=False, cap_end=False, mat_index=m_belt)
        # Cabos colgantes del nudo al frente-derecha
        for side_k, len_k in ((-0.020, 0.11), (-0.036, 0.085)):
            knot_top = Vector((side_k, y_w - (ry_w + ease + 0.010), p.spine_z))
            k_rings = [
                _ring_points(knot_top, belt_r * 1.1, belt_r * 1.1, 6),
                _ring_points(knot_top + Vector((side_k * 0.4, -0.008, -len_k)), belt_r * 0.8, belt_r * 0.8, 6),
            ]
            _loft_rings(bm, k_rings, cap_start=True, cap_end=True, mat_index=m_belt)

    # 2. Mangas hasta sleeve_frac (0..1 del largo brazo+antebrazo)
    layout = rig.compute_bone_layout(p)
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        sh = layout[f"{side}UpperArm"][0]
        el = layout[f"{side}LowerArm"][0]
        wr = layout[f"{side}Hand"][0]

        pts: List[Tuple[Vector, float]] = [
            (sh + (el - sh) * -0.06 - Vector((0.0, 0.0, 0.006)), p.upper_arm_r * 0.90 + ease),
            (sh + Vector((0.0, 0.0, 0.004)), p.upper_arm_r * 1.08 + ease + 0.004),
            (sh + (el - sh) * 0.14, p.upper_arm_r * 1.06 + ease),
            (sh + (el - sh) * 0.50, p.upper_arm_r * 0.94 + ease),
        ]
        if sleeve_frac > 0.52:
            pts.append((el, p.elbow_r + ease + 0.004))
            t_fore = min(0.96, (sleeve_frac - 0.52) / 0.48)
            pts.append((el.lerp(wr, t_fore * 0.5), p.elbow_r * 0.98 + ease))
            pts.append((el.lerp(wr, t_fore), p.wrist_r * 1.12 + ease))
        else:
            t_ua = max(0.28, sleeve_frac / 0.52)
            pts.append((sh.lerp(el, t_ua), p.upper_arm_r * 0.90 + ease))

        sl_rings: List[List[Vector]] = []
        for idx, (ctr, rad) in enumerate(pts):
            tan = (pts[idx + 1][0] - ctr) if idx < len(pts) - 1 else (ctr - pts[idx - 1][0])
            ax_x, ax_y = _frame_axes(tan, Vector((0.0, -1.0, 0.0)))
            sl_rings.append(_ring_points(ctr, rad, rad, 12, axis_x=ax_x, axis_y=ax_y))
        _loft_rings(bm, sl_rings, cap_start=True, cap_end=True, mat_index=m_main)

        if has_rolled_cuff:
            c_end, r_end = pts[-1]
            c_tan = (c_end - pts[-2][0]).normalized()
            ax_x, ax_y = _frame_axes(c_tan, Vector((0.0, -1.0, 0.0)))
            cuff = [
                _ring_points(c_end - c_tan * 0.018, r_end + 0.006, r_end + 0.006, 12, axis_x=ax_x, axis_y=ax_y),
                _ring_points(c_end + c_tan * 0.006, r_end + 0.006, r_end + 0.006, 12, axis_x=ax_x, axis_y=ax_y),
            ]
            _loft_rings(bm, cuff, cap_start=True, cap_end=True, mat_index=m_det)

    mat_list = [mats[main_mat_key], mats[detail_mat_key], mats["cordel_bramante"]]
    return _new_mesh_obj(name, bm, mat_list)


def _build_bottom_garment(
    name: str,
    p: rig.CharacterProportions,
    mats: Dict[str, bpy.types.Material],
    leg_end_frac: float,
    ease: float,
    has_rolled_hem: bool = False,
    is_skirt: bool = False,
) -> bpy.types.Object:
    """Construye pantalon largo, remangado, calzon o falda con mallas."""
    bm = bmesh.new()
    m_main = 0
    m_det = 1

    # Cintura, cadera y entrepierna continua (sin hueco triangular ni poke-through)
    waist_rings = []
    for z, extra_y, bulge in ((p.hip_z - 0.088, 0.004, 1.05), (p.hip_z - 0.035, 0.002, 1.08), (p.pelvis_z + 0.01, 0.001, 1.07), (p.spine_z - 0.015, 0.0, 1.05)):
        y_off, rx, ry = _interp_torso_section(p, z)
        rx_eff = max(rx + ease + 0.004, p.hip_x * 1.22 + p.thigh_top_r) if z < p.hip_z else rx + ease + 0.004
        ry_eff = max(ry + ease + 0.010, p.thigh_top_r + ease + 0.008) if z < p.hip_z else ry + ease + 0.008
        waist_rings.append(_ring_points(Vector((0.0, y_off + extra_y, z)), rx_eff, ry_eff, 20, superellipse=2.2, front_bulge=bulge))
    _loft_rings(bm, waist_rings, cap_start=True, cap_end=True, mat_index=m_main)

    # Piernas (para falda construimos mallas ajustadas + vuelo de falda encima)
    leg_ease = 0.006 if is_skirt else ease
    eff_frac = 0.96 if is_skirt else leg_end_frac
    for sx in (1.0, -1.0):
        secs = _leg_sections(p, sx)
        max_idx = max(3, min(len(secs) - 1, int(round(eff_frac * (len(secs) - 1)))))
        sub = secs[: max_idx + 1]
        l_rings: List[List[Vector]] = []
        for idx, (ctr, rx, ry) in enumerate(sub):
            tan = (sub[idx + 1][0] - ctr) if idx < len(sub) - 1 else (ctr - sub[idx - 1][0])
            ax_x, ax_y = _frame_axes(tan, Vector((0.0, -1.0, 0.0)))
            if ax_x.x < 0:
                ax_x = -ax_x
            l_rings.append(_ring_points(ctr, rx + leg_ease, ry + leg_ease, 14, axis_x=ax_x, axis_y=ax_y))
        _loft_rings(bm, l_rings, cap_start=True, cap_end=True, mat_index=m_det if is_skirt else m_main)

        if has_rolled_hem:
            c_end, rx_e, ry_e = sub[-1]
            c_tan = (c_end - sub[-2][0]).normalized()
            ax_x, ax_y = _frame_axes(c_tan, Vector((0.0, -1.0, 0.0)))
            if ax_x.x < 0:
                ax_x = -ax_x
            cuff = [
                _ring_points(c_end - c_tan * 0.022, rx_e + ease + 0.007, ry_e + ease + 0.007, 14, axis_x=ax_x, axis_y=ax_y),
                _ring_points(c_end + c_tan * 0.006, rx_e + ease + 0.007, ry_e + ease + 0.007, 14, axis_x=ax_x, axis_y=ax_y),
            ]
            _loft_rings(bm, cuff, cap_start=True, cap_end=True, mat_index=m_det)

    if is_skirt:
        # Vuelo estilizado de la falda desde pelvis hasta encima de la rodilla
        skirt_z = [
            (p.spine_z - 0.015, p.waist_rx + ease, p.waist_ry + ease),
            (p.pelvis_z + 0.01, p.pelvis_rx + ease + 0.012, p.pelvis_ry + ease + 0.012),
            (p.hip_z - 0.03, p.pelvis_rx + ease + 0.032, p.pelvis_ry + ease + 0.028),
            (p.knee_z + (p.hip_z - p.knee_z) * 0.35, p.pelvis_rx + ease + 0.056, p.pelvis_ry + ease + 0.044),
        ]
        sk_rings = [_ring_points(Vector((0.0, 0.004, z)), rx, ry, 24, superellipse=2.1) for z, rx, ry in skirt_z]
        _loft_rings(bm, sk_rings, cap_start=True, cap_end=True, mat_index=m_main)

    return _new_mesh_obj(name, bm, [mats["ropa_inferior"], mats["ropa_inferior_detalle"]])


def _build_footwear(
    name: str,
    p: rig.CharacterProportions,
    mats: Dict[str, bpy.types.Material],
    is_sneaker: bool,
) -> bpy.types.Object:
    """Construye calzado (alpargatas de epoca o zapatillas actuales) con suela plana en Z=0."""
    bm = bmesh.new()
    layout = rig.compute_bone_layout(p)
    pad_w = 0.007 if is_sneaker else 0.004
    sole_h = 0.014 if is_sneaker else 0.008
    upper_h_mul = 1.15 if is_sneaker else 0.85

    for sx in (1.0, -1.0):
        side = "Left" if sx > 0 else "Right"
        ankle = layout[f"{side}Foot"][0]
        ball = layout[f"{side}Toes"][0]
        toe = layout[f"{side}Toes"][1]
        fx = ankle.x
        hw = p.foot_width * 0.5 + pad_w

        slices = [
            (p.foot_heel_y + 0.005, hw * 0.74, p.ankle_z * 0.92 * upper_h_mul),
            (ankle.y, hw * 0.88, p.ankle_z * 1.04 * upper_h_mul),
            ((ankle.y + ball.y) * 0.5, hw * 0.96, p.ankle_z * 0.80 * upper_h_mul),
            (ball.y, hw * 1.02, p.ankle_z * 0.56 * upper_h_mul),
            ((ball.y + toe.y) * 0.5, hw * 0.92, p.ankle_z * 0.44 * upper_h_mul),
            (toe.y - 0.015, hw * 0.62, p.ankle_z * 0.30 * upper_h_mul),
        ]

        # Suela en Z = 0 .. sole_h
        s_rings = []
        u_rings = []
        n_f = 12
        for fy, fhw, fh in slices:
            sr = []
            ur = []
            for i in range(n_f):
                ang = (i / n_f) * math.tau
                ca = math.cos(ang)
                sa = math.sin(ang)
                sr.append(Vector((fx + ca * (fhw + 0.002), fy, 0.0 if sa <= 0 else sole_h)))
                uz = sole_h * 0.75 if sa <= 0 else max(sole_h, (sa ** 0.72) * fh)
                ur.append(Vector((fx + ca * fhw, fy, uz)))
            s_rings.append(sr)
            u_rings.append(ur)
        _loft_rings(bm, s_rings, cap_start=True, cap_end=True, mat_index=1)
        _loft_rings(bm, u_rings, cap_start=True, cap_end=True, mat_index=0)

    return _new_mesh_obj(name, bm, [mats["calzado"], mats["calzado_suela"]])


# ---------------------------------------------------------------------------
# Peinados y gorros intercambiables (emparentados al hueso Head)
# ---------------------------------------------------------------------------

def _parent_to_head_bone(obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones["Head"]
    # En Blender parent_type='BONE' ancla a la PUNTA (tail) del hueso
    bone_tail_mat = arm_obj.matrix_world @ pb.matrix @ Matrix.Translation((0.0, pb.bone.length, 0.0))
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = "Head"
    obj.matrix_parent_inverse = bone_tail_mat.inverted()
    bpy.context.view_layer.update()


def _build_hairstyles(p: rig.CharacterProportions, arm_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    hz = p.head_z
    ht = p.head_top_z
    hc = Vector((0.0, 0.004, hz + (ht - hz) * 0.62))
    rx, ry, rz = p.head_rx, p.head_ry, (ht - hz) * 0.50
    hair_objs: List[bpy.types.Object] = []

    def mk_hair(name: str, builder: Callable[[bmesh.types.BMesh], None]) -> bpy.types.Object:
        bm = bmesh.new()
        builder(bm)
        obj = _new_mesh_obj(name, bm, [mats["pelo"]])
        _parent_to_head_bone(obj, arm_obj)
        hair_objs.append(obj)
        return obj

    def add_skullcap(bm: bmesh.types.BMesh, pad: float = 0.010, back_drop: float = 0.0) -> None:
        rings = []
        levels = [
            (0.24 + back_drop, 0.016, 0.94, 0.96),
            (0.46 + back_drop * 0.4, 0.010, 1.02, 1.04),
            (0.68, 0.006, 1.06, 1.08),
            (0.84, 0.004, 1.00, 1.04),
            (0.95, 0.006, 0.80, 0.84),
            (1.03, 0.008, 0.38, 0.40),
        ]
        for f, y_off, sx_m, sy_m in levels:
            zc = hz + (ht - hz) * max(0.22, f)
            ring = []
            for i in range(18):
                ang = (i / 18) * math.tau
                ca, sa = math.cos(ang), math.sin(ang)
                # Frente descubierto solo en la parte baja (sa < -0.25 y f < 0.78)
                z_mod = zc
                if sa < -0.25 and f < 0.78:
                    z_mod += (-sa - 0.25) * (ht - hz) * (0.28 * (0.78 - f) / 0.54)
                ring.append(Vector((ca * (rx + pad) * sx_m, y_off + sa * (ry + pad) * sy_m, z_mod)))
            rings.append(ring)
        _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=0)

    # 1. pelo_corto_despeinado
    def _tousled(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.011, back_drop=-0.06)
        # Mechones despeinados en flequillo y coronilla
        for x_off, y_off, z_off, ang_z, rad in (
            (-0.032, -ry * 0.92, ht - 0.045, 25.0, 0.022),
            (0.0, -ry * 0.96, ht - 0.038, -10.0, 0.024),
            (0.036, -ry * 0.90, ht - 0.046, -28.0, 0.021),
            (-0.025, 0.01, ht + 0.008, 15.0, 0.026),
            (0.028, 0.02, ht + 0.006, -20.0, 0.025),
        ):
            rot = Matrix.Rotation(math.radians(ang_z), 3, "Z") @ Matrix.Rotation(math.radians(22.0), 3, "X")
            _add_uv_sphere_at(bm, Vector((x_off, y_off, z_off)), (rad * 0.85, rad * 1.45, rad * 0.75), 8, 6, 0, rot)

    # 2. pelo_corto_peinado
    def _neat(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.009, back_drop=-0.04)
        rot = Matrix.Rotation(math.radians(-12.0), 3, "Y")
        _add_uv_sphere_at(bm, Vector((0.015, -0.015, ht - 0.015)), (rx * 0.82, ry * 0.86, 0.026), 12, 6, 0, rot)

    # 3. pelo_media_melena
    def _bob(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.012, back_drop=-0.10)
        # Cortina lateral y trasera cayendo hasta el cuello
        for sx in (1.0, -1.0):
            side_rings = [
                _ring_points(Vector((sx * (rx * 0.95), 0.015, ht - 0.06)), 0.024, 0.058, 10),
                _ring_points(Vector((sx * (rx * 1.04), 0.025, hz + 0.04)), 0.026, 0.062, 10),
                _ring_points(Vector((sx * (rx * 0.98), 0.032, p.neck_z - 0.02)), 0.020, 0.052, 10),
            ]
            _loft_rings(bm, side_rings, cap_start=True, cap_end=True, mat_index=0)
        back_rings = [
            _ring_points(Vector((0.0, ry * 0.75, ht - 0.07)), rx * 0.95, 0.028, 12),
            _ring_points(Vector((0.0, ry * 0.86, hz + 0.03)), rx * 0.98, 0.030, 12),
            _ring_points(Vector((0.0, ry * 0.82, p.neck_z - 0.02)), rx * 0.86, 0.022, 12),
        ]
        _loft_rings(bm, back_rings, cap_start=True, cap_end=True, mat_index=0)

    # 4. pelo_coleta
    def _ponytail(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.009, back_drop=0.0)
        # Coletero + coleta trasera curva
        tail_base = Vector((0.0, ry * 1.05, hz + (ht - hz) * 0.56))
        _add_uv_sphere_at(bm, tail_base, (0.018, 0.018, 0.018), 8, 6, 0)
        pt_rings = [
            _ring_points(tail_base + Vector((0, 0.008, -0.005)), 0.018, 0.018, 10),
            _ring_points(tail_base + Vector((0, 0.036, -0.045)), 0.028, 0.024, 10),
            _ring_points(tail_base + Vector((0, 0.048, -0.105)), 0.022, 0.018, 10),
            _ring_points(tail_base + Vector((0, 0.045, -0.155)), 0.010, 0.010, 10),
        ]
        _loft_rings(bm, pt_rings, cap_start=True, cap_end=True, mat_index=0)

    # 5. pelo_rizado
    def _curly(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.012, back_drop=-0.04)
        for i in range(14):
            ang = (i / 14) * math.tau
            lat = 0.35 if i % 2 == 0 else 0.75
            if math.sin(ang) < -0.55 and lat < 0.5:
                continue
            px = math.cos(ang) * (rx + 0.014) * math.cos(lat * 0.7)
            py = 0.006 + math.sin(ang) * (ry + 0.014) * math.cos(lat * 0.7)
            pz = hc.z + math.sin(lat) * (rz + 0.012)
            _add_uv_sphere_at(bm, Vector((px, py, pz)), (0.027, 0.027, 0.026), 8, 6, 0)
        _add_uv_sphere_at(bm, Vector((0.0, 0.005, ht + 0.006)), (0.038, 0.038, 0.028), 8, 6, 0)

    # 6. pelo_rapado
    def _buzz(bm: bmesh.types.BMesh) -> None:
        add_skullcap(bm, pad=0.004, back_drop=0.04)

    mk_hair("pelo_corto_despeinado", _tousled)
    mk_hair("pelo_corto_peinado", _neat)
    mk_hair("pelo_media_melena", _bob)
    mk_hair("pelo_coleta", _ponytail)
    mk_hair("pelo_rizado", _curly)
    mk_hair("pelo_rapado", _buzz)
    return hair_objs


def _build_hats(p: rig.CharacterProportions, arm_obj: bpy.types.Object, mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    hz = p.head_z
    ht = p.head_top_z
    rx, ry = p.head_rx, p.head_ry
    brow_z = hz + (ht - hz) * 0.70
    hat_objs: List[bpy.types.Object] = []

    def mk_hat(name: str, builder: Callable[[bmesh.types.BMesh], None]) -> bpy.types.Object:
        bm = bmesh.new()
        builder(bm)
        obj = _new_mesh_obj(name, bm, [mats["gorro"], mats["gorro_detalle"]])
        _parent_to_head_bone(obj, arm_obj)
        hat_objs.append(obj)
        return obj

    # 1. gorro_boina_epoca (boina cantabra marinera ladeada con rabillo)
    def _boina(bm: bmesh.types.BMesh) -> None:
        tilt = Matrix.Rotation(math.radians(-7.0), 3, "Y") @ Matrix.Rotation(math.radians(8.0), 3, "X")
        base_c = Vector((0.004, 0.008, brow_z + 0.012))
        rings = [
            _ring_points(base_c + tilt @ Vector((0, 0, -0.008)), rx + 0.012, ry + 0.012, 22),
            _ring_points(base_c + tilt @ Vector((0, 0, 0.015)), rx + 0.036, ry + 0.036, 22),
            _ring_points(base_c + tilt @ Vector((0, 0, 0.038)), rx + 0.042, ry + 0.042, 22),
            _ring_points(base_c + tilt @ Vector((0, 0, 0.056)), (rx + 0.020) * 0.85, (ry + 0.020) * 0.85, 22),
            _ring_points(base_c + tilt @ Vector((0, 0, 0.064)), 0.025, 0.025, 22),
        ]
        _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=0)
        # Rabillo superior de la boina
        stem = [
            _ring_points(base_c + tilt @ Vector((0, 0, 0.062)), 0.005, 0.005, 8),
            _ring_points(base_c + tilt @ Vector((0.004, 0.004, 0.078)), 0.004, 0.004, 8),
        ]
        _loft_rings(bm, stem, cap_start=True, cap_end=True, mat_index=1)

    # 2. gorro_gorra_marinera (gorra plana de plato s. XIX con visera oscura)
    def _sailor_cap(bm: bmesh.types.BMesh) -> None:
        c0 = Vector((0.0, 0.005, brow_z + 0.008))
        rings = [
            _ring_points(c0, rx + 0.012, ry + 0.012, 20),
            _ring_points(c0 + Vector((0, 0, 0.022)), rx + 0.014, ry + 0.014, 20),
            _ring_points(c0 + Vector((0, 0.008, 0.048)), rx + 0.030, ry + 0.030, 20),
            _ring_points(c0 + Vector((0, 0.010, 0.056)), rx + 0.022, ry + 0.022, 20),
        ]
        _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=0)
        # Visera rigida hacia -Y
        visor_rings = [
            _ring_points(Vector((0, -ry * 0.72, brow_z + 0.008)), rx * 0.86, 0.012, 12),
            _ring_points(Vector((0, -ry * 1.18, brow_z - 0.004)), rx * 0.82, 0.024, 12),
            _ring_points(Vector((0, -ry * 1.44, brow_z - 0.012)), rx * 0.56, 0.010, 12),
        ]
        _loft_rings(bm, visor_rings, cap_start=True, cap_end=True, mat_index=1)

    # 3. gorro_gorra_actual (gorra deportiva moderna con visera curva limpia)
    def _baseball_cap(bm: bmesh.types.BMesh) -> None:
        c0 = Vector((0.0, 0.004, brow_z - 0.004))
        rings = [
            _ring_points(c0, rx + 0.019, ry + 0.019, 20),
            _ring_points(c0 + Vector((0, 0, 0.036)), rx + 0.016, ry + 0.016, 20),
            _ring_points(c0 + Vector((0, 0, 0.068)), rx * 0.78, ry * 0.78, 20),
            _ring_points(c0 + Vector((0, 0, 0.082)), 0.025, 0.025, 20),
        ]
        _loft_rings(bm, rings, cap_start=True, cap_end=True, mat_index=0)
        visor_rings = [
            _ring_points(Vector((0, -ry * 1.12, brow_z - 0.002)), rx * 0.82, 0.006, 12),
            _ring_points(Vector((0, -ry * 1.54, brow_z - 0.006)), rx * 0.78, 0.006, 12),
            _ring_points(Vector((0, -ry * 1.80, brow_z - 0.012)), rx * 0.50, 0.004, 12),
        ]
        _loft_rings(bm, visor_rings, cap_start=True, cap_end=True, mat_index=1)

    # 4. gorro_gorro_lana (gorro de punto con borde doblado)
    def _beanie(bm: bmesh.types.BMesh) -> None:
        c0 = Vector((0.0, 0.006, brow_z))
        # Borde doblado
        brim = [
            _ring_points(c0, rx + 0.017, ry + 0.017, 20),
            _ring_points(c0 + Vector((0, 0, 0.032)), rx + 0.018, ry + 0.018, 20),
        ]
        _loft_rings(bm, brim, cap_start=True, cap_end=True, mat_index=1)
        # Copa
        crown = [
            _ring_points(c0 + Vector((0, 0, 0.026)), rx + 0.013, ry + 0.013, 20),
            _ring_points(c0 + Vector((0, 0, 0.062)), rx * 0.92, ry * 0.92, 20),
            _ring_points(c0 + Vector((0, 0, 0.095)), rx * 0.56, ry * 0.56, 20),
            _ring_points(c0 + Vector((0, 0, 0.112)), 0.016, 0.016, 20),
        ]
        _loft_rings(bm, crown, cap_start=True, cap_end=True, mat_index=0)

    mk_hat("gorro_boina_epoca", _boina)
    mk_hat("gorro_gorra_marinera", _sailor_cap)
    mk_hat("gorro_gorra_actual", _baseball_cap)
    mk_hat("gorro_gorro_lana", _beanie)
    return hat_objs


# ---------------------------------------------------------------------------
# Construccion completa de una base (adulto o nino) y exportacion
# ---------------------------------------------------------------------------

def _skin_and_parent(
    obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    p: rig.CharacterProportions,
    is_skirt: bool = False,
) -> None:
    rig.transfer_weights_from_body(obj, body_obj, smooth_repeat=3)
    if is_skirt:
        # Suavizado extra entre muslos para que el vuelo de la falda no se parta al caminar
        for v in obj.data.vertices:
            if v.co.z < p.hip_z - 0.02 and abs(v.co.x) < p.pelvis_rx * 0.45:
                for g in v.groups:
                    bname = obj.vertex_groups[g.group].name
                    if bname in ("LeftUpperLeg", "RightUpperLeg"):
                        g.weight *= 0.55
                obj.vertex_groups["Hips"].add([v.index], 0.45, "ADD")
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        try:
            bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
            bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")

    obj.parent = arm_obj
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    _apply_garment_silhouette_keys(obj, p)


def build_base(kind: str) -> Tuple[Path, Path]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = rig.get_proportions(kind)
    mats = create_material_library()

    arm_obj = rig.create_armature(p, name="Esqueleto")

    # 1. Cuerpo principal
    bm_body = bmesh.new()
    body_mat_list = [
        mats["piel"],
        mats["esclerotica"],
        mats["iris"],
        mats["pupila"],
        mats["cejas"],
        mats["boca_interior"],
        mats["dientes"],
    ]
    mat_idx = {
        "piel": 0,
        "esclerotica": 1,
        "iris": 2,
        "pupila": 3,
        "cejas": 4,
        "boca_interior": 5,
        "dientes": 6,
    }
    _build_head_and_torso(bm_body, p, mat_idx)
    _build_limbs_and_hands(bm_body, p, mat_idx)
    face_part_verts = _build_face_details(bm_body, p, mat_idx)
    body_obj = _new_mesh_obj("Cuerpo", bm_body, body_mat_list)

    # Pesos de cuerpo (incluyendo ojos, cejas y dientes en una sola pasada sin vg.remove)
    override_bones: Dict[int, str] = {}
    for bkey, bname in (("left_eye", "LeftEye"), ("right_eye", "RightEye"), ("jaw", "Jaw"), ("head", "Head")):
        for vi in face_part_verts[bkey]:
            override_bones[vi] = bname
    rig.assign_body_skin_weights(body_obj, arm_obj, p, part_hint="body", override_bone_by_vert=override_bones)

    body_obj.parent = arm_obj
    mod_b = body_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod_b.object = arm_obj
    _apply_body_shape_keys(body_obj, p)

    # 2. Vestuario superior e inferior (Epoca + Actual)
    chaq_name = "ropa_epoca_chaqueton_muergo" if kind == "nino" else "ropa_epoca_chaqueton"
    garments: List[Tuple[bpy.types.Object, bool]] = [
        (_build_top_garment("ropa_epoca_camisa_muelle", p, mats, sleeve_frac=0.68, ease=0.014, hem_z=p.hip_z - 0.05, collar_type="cuello_camisa", has_rolled_cuff=True, open_front=True), False),
        (_build_top_garment(chaq_name, p, mats, sleeve_frac=0.92, ease=0.025, hem_z=p.hip_z - 0.13, collar_type="solapa_chaqueton", has_cord_belt=True, has_rolled_cuff=True, open_front=True, main_mat_key="ropa_chaqueton", detail_mat_key="ropa_chaqueton"), False),
        (_build_top_garment("ropa_actual_camiseta", p, mats, sleeve_frac=0.38, ease=0.012, hem_z=p.hip_z - 0.04, collar_type="none"), False),
        (_build_top_garment("ropa_actual_sudadera", p, mats, sleeve_frac=0.95, ease=0.018, hem_z=p.pelvis_z + 0.005, collar_type="none", has_hood=True), False),
        (_build_top_garment("ropa_actual_chaqueta_nautica", p, mats, sleeve_frac=0.96, ease=0.020, hem_z=p.hip_z - 0.08, collar_type="cuello_camisa"), False),
        (_build_bottom_garment("ropa_epoca_pantalon_remangado", p, mats, leg_end_frac=0.72, ease=0.016, has_rolled_hem=True), False),
        (_build_bottom_garment("ropa_actual_pantalon_vaquero", p, mats, leg_end_frac=0.96, ease=0.014, has_rolled_hem=False), False),
        (_build_bottom_garment("ropa_actual_pantalon_corto", p, mats, leg_end_frac=0.36, ease=0.016, has_rolled_hem=False), False),
        (_build_bottom_garment("ropa_actual_falda_paseo", p, mats, leg_end_frac=0.96, ease=0.013, is_skirt=True), True),
        (_build_footwear("calzado_epoca_alpargatas", p, mats, is_sneaker=False), False),
        (_build_footwear("calzado_actual_zapatillas", p, mats, is_sneaker=True), False),
    ]
    if kind == "nino":
        garments.append((_build_bottom_garment("ropa_epoca_calzon_bano", p, mats, leg_end_frac=0.28, ease=0.022, has_rolled_hem=False), False))

    for g_obj, is_skirt in garments:
        _skin_and_parent(g_obj, arm_obj, body_obj, p, is_skirt=is_skirt)

    # 3. Peinados y gorros (emparentados al hueso Head)
    _build_hairstyles(p, arm_obj, mats)
    _build_hats(p, arm_obj, mats)

    # 4. Animaciones base
    rig.build_base_animations(arm_obj, p)

    # 5. Guardar .blend editable y exportar .glb para Godot
    blend_dir = PACK_DIR / "blend"
    blend_dir.mkdir(parents=True, exist_ok=True)
    blend_path = blend_dir / f"{kind}_base.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    glb_dir = REPO_ROOT / "game" / "santander_stories" / "pack_01_raqueros" / "personajes"
    glb_dir.mkdir(parents=True, exist_ok=True)
    glb_path = glb_dir / f"{kind}_base.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_def_bones=False,
        export_morph=True,
        export_morph_normal=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_optimize_animation_size=False,
    )
    print(f"OK {kind}: blend={blend_path} glb={glb_path}")
    return blend_path, glb_path


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", choices=("adulto", "nino", "ambos"), default="ambos")
    args = parser.parse_args(argv)
    targets = ("adulto", "nino") if args.base == "ambos" else (args.base,)
    for t in targets:
        build_base(t)


if __name__ == "__main__":
    main()
