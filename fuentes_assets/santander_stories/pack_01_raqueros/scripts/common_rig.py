"""Infraestructura compartida de esqueleto humanoide, skinning e IK para Santander Stories.

Compatible con Blender 5.0 (Layered Actions / NLA -> glTF 2.0) y Godot 4.7
(SkeletonProfileHumanoid + BoneAttachment3D).

Convencion de ejes en Blender:
  - Frente del personaje: -Y (en glTF con export_yup=True pasa a +Z)
  - Arriba: +Z (en glTF pasa a +Y)
  - Izquierda del personaje: +X (en glTF pasa a +X)
  - Plantas de los pies en reposo: Z = 0.0
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector


# Lista canonica de huesos compartida por adulto_base y nino_base (60 huesos).
BONE_ORDER: Tuple[str, ...] = (
    "Root",
    "Hips",
    "Spine",
    "Chest",
    "UpperChest",
    "Neck",
    "Head",
    "Jaw",
    "LeftEye",
    "RightEye",
    "Socket_Head",
    "Socket_Mouth",
    "LeftShoulder",
    "LeftUpperArm",
    "LeftLowerArm",
    "LeftHand",
    "Socket_Hand_L",
    "LeftThumbMetacarpal",
    "LeftThumbProximal",
    "LeftThumbDistal",
    "LeftIndexProximal",
    "LeftIndexIntermediate",
    "LeftIndexDistal",
    "LeftMiddleProximal",
    "LeftMiddleIntermediate",
    "LeftMiddleDistal",
    "LeftRingProximal",
    "LeftRingIntermediate",
    "LeftRingDistal",
    "LeftLittleProximal",
    "LeftLittleIntermediate",
    "LeftLittleDistal",
    "RightShoulder",
    "RightUpperArm",
    "RightLowerArm",
    "RightHand",
    "Socket_Hand_R",
    "RightThumbMetacarpal",
    "RightThumbProximal",
    "RightThumbDistal",
    "RightIndexProximal",
    "RightIndexIntermediate",
    "RightIndexDistal",
    "RightMiddleProximal",
    "RightMiddleIntermediate",
    "RightMiddleDistal",
    "RightRingProximal",
    "RightRingIntermediate",
    "RightRingDistal",
    "RightLittleProximal",
    "RightLittleIntermediate",
    "RightLittleDistal",
    "LeftUpperLeg",
    "LeftLowerLeg",
    "LeftFoot",
    "LeftToes",
    "RightUpperLeg",
    "RightLowerLeg",
    "RightFoot",
    "RightToes",
)

SOCKET_BONES = {"Root", "Socket_Head", "Socket_Mouth", "Socket_Hand_L", "Socket_Hand_R"}


@dataclass(frozen=True)
class CharacterProportions:
    """Medidas anatomicas especificas por edad en metros (no escalado uniforme)."""

    name: str
    height: float
    # Eje vertical (Z) de centros articulares
    ankle_z: float
    knee_z: float
    hip_z: float
    pelvis_z: float
    spine_z: float
    chest_z: float
    upper_chest_z: float
    neck_z: float
    head_z: float
    head_top_z: float
    # Anchuras y longitudes (X, Y)
    hip_x: float
    hip_y: float
    knee_y: float
    ankle_y: float
    foot_ball_y: float
    foot_toe_y: float
    foot_heel_y: float
    foot_width: float
    shoulder_root_x: float
    shoulder_x: float
    shoulder_z: float
    upper_arm_len: float
    lower_arm_len: float
    hand_len: float
    hand_width: float
    arm_drop_deg: float
    # Cabeza y rostro
    head_rx: float
    head_ry: float
    head_rz: float
    eye_x: float
    eye_y: float
    eye_z: float
    mouth_y: float
    mouth_z: float
    jaw_pivot_y: float
    jaw_pivot_z: float
    # Volúmenes corporales (radios en X, Y)
    pelvis_rx: float
    pelvis_ry: float
    waist_rx: float
    waist_ry: float
    chest_rx: float
    chest_ry: float
    neck_r: float
    thigh_top_r: float
    knee_r: float
    calf_r: float
    ankle_r: float
    upper_arm_r: float
    elbow_r: float
    wrist_r: float
    # Parametros de animacion adaptados a su longitud de zancada
    stride_len: float
    step_lift: float
    hip_sway: float


ADULT_PROPS = CharacterProportions(
    name="adulto",
    height=1.74,
    ankle_z=0.075,
    knee_z=0.470,
    hip_z=0.875,
    pelvis_z=0.895,
    spine_z=1.015,
    chest_z=1.185,
    upper_chest_z=1.345,
    neck_z=1.455,
    head_z=1.535,
    head_top_z=1.740,
    hip_x=0.095,
    hip_y=0.005,
    knee_y=-0.015,
    ankle_y=0.018,
    foot_ball_y=-0.118,
    foot_toe_y=-0.188,
    foot_heel_y=0.068,
    foot_width=0.092,
    shoulder_root_x=0.055,
    shoulder_x=0.188,
    shoulder_z=1.395,
    upper_arm_len=0.285,
    lower_arm_len=0.255,
    hand_len=0.172,
    hand_width=0.082,
    arm_drop_deg=54.0,
    head_rx=0.086,
    head_ry=0.102,
    head_rz=0.112,
    eye_x=0.032,
    eye_y=-0.090,
    eye_z=1.630,
    mouth_y=-0.096,
    mouth_z=1.572,
    jaw_pivot_y=-0.025,
    jaw_pivot_z=1.592,
    pelvis_rx=0.148,
    pelvis_ry=0.105,
    waist_rx=0.128,
    waist_ry=0.092,
    chest_rx=0.168,
    chest_ry=0.114,
    neck_r=0.052,
    thigh_top_r=0.080,
    knee_r=0.053,
    calf_r=0.056,
    ankle_r=0.036,
    upper_arm_r=0.048,
    elbow_r=0.036,
    wrist_r=0.027,
    stride_len=0.56,
    step_lift=0.085,
    hip_sway=0.030,
)

CHILD_PROPS = CharacterProportions(
    name="nino",
    height=1.36,
    ankle_z=0.058,
    knee_z=0.355,
    hip_z=0.665,
    pelvis_z=0.685,
    spine_z=0.785,
    chest_z=0.920,
    upper_chest_z=1.045,
    neck_z=1.132,
    head_z=1.195,
    head_top_z=1.385,
    hip_x=0.074,
    hip_y=0.004,
    knee_y=-0.012,
    ankle_y=0.014,
    foot_ball_y=-0.092,
    foot_toe_y=-0.148,
    foot_heel_y=0.054,
    foot_width=0.076,
    shoulder_root_x=0.042,
    shoulder_x=0.145,
    shoulder_z=1.085,
    upper_arm_len=0.220,
    lower_arm_len=0.198,
    hand_len=0.136,
    hand_width=0.066,
    arm_drop_deg=54.0,
    head_rx=0.082,
    head_ry=0.096,
    head_rz=0.104,
    eye_x=0.030,
    eye_y=-0.086,
    eye_z=1.280,
    mouth_y=-0.089,
    mouth_z=1.228,
    jaw_pivot_y=-0.022,
    jaw_pivot_z=1.246,
    pelvis_rx=0.114,
    pelvis_ry=0.086,
    waist_rx=0.102,
    waist_ry=0.078,
    chest_rx=0.128,
    chest_ry=0.092,
    neck_r=0.042,
    thigh_top_r=0.062,
    knee_r=0.042,
    calf_r=0.044,
    ankle_r=0.030,
    upper_arm_r=0.038,
    elbow_r=0.029,
    wrist_r=0.022,
    stride_len=0.43,
    step_lift=0.070,
    hip_sway=0.024,
)


def get_proportions(kind: str) -> CharacterProportions:
    if kind == "adulto":
        return ADULT_PROPS
    if kind == "nino":
        return CHILD_PROPS
    raise ValueError(f"Base desconocida: {kind}")


def compute_bone_layout(p: CharacterProportions) -> Dict[str, Tuple[Vector, Vector, Optional[str], Vector]]:
    """Devuelve {bone_name: (head, tail, parent_name, z_align_hint)} en espacio mundo Blender."""
    layout: Dict[str, Tuple[Vector, Vector, Optional[str], Vector]] = {}
    fwd = Vector((0.0, -1.0, 0.0))
    back = Vector((0.0, 1.0, 0.0))
    up = Vector((0.0, 0.0, 1.0))

    # Columna y cabeza
    layout["Root"] = (Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 0.14)), None, fwd)
    layout["Hips"] = (Vector((0.0, 0.0, p.pelvis_z)), Vector((0.0, 0.0, p.spine_z)), "Root", fwd)
    layout["Spine"] = (Vector((0.0, 0.0, p.spine_z)), Vector((0.0, 0.0, p.chest_z)), "Hips", fwd)
    layout["Chest"] = (Vector((0.0, 0.0, p.chest_z)), Vector((0.0, 0.0, p.upper_chest_z)), "Spine", fwd)
    layout["UpperChest"] = (Vector((0.0, 0.0, p.upper_chest_z)), Vector((0.0, 0.0, p.neck_z)), "Chest", fwd)
    layout["Neck"] = (Vector((0.0, 0.0, p.neck_z)), Vector((0.0, 0.0, p.head_z)), "UpperChest", fwd)
    layout["Head"] = (Vector((0.0, 0.0, p.head_z)), Vector((0.0, 0.0, p.head_top_z)), "Neck", fwd)

    # Facial + sockets de cabeza/boca
    jaw_h = Vector((0.0, p.jaw_pivot_y, p.jaw_pivot_z))
    jaw_t = Vector((0.0, p.mouth_y + 0.008, p.mouth_z - 0.036))
    layout["Jaw"] = (jaw_h, jaw_t, "Head", up)
    eye_len = 0.025
    layout["LeftEye"] = (Vector((p.eye_x, p.eye_y + 0.012, p.eye_z)), Vector((p.eye_x, p.eye_y - eye_len + 0.012, p.eye_z)), "Head", up)
    layout["RightEye"] = (Vector((-p.eye_x, p.eye_y + 0.012, p.eye_z)), Vector((-p.eye_x, p.eye_y - eye_len + 0.012, p.eye_z)), "Head", up)
    layout["Socket_Head"] = (Vector((0.0, 0.0, p.head_top_z - 0.01)), Vector((0.0, 0.0, p.head_top_z + 0.05)), "Head", fwd)
    layout["Socket_Mouth"] = (Vector((0.0, p.mouth_y - 0.004, p.mouth_z)), Vector((0.0, p.mouth_y - 0.044, p.mouth_z)), "Head", up)

    # Piernas (con ligero doblez anatomico de rodilla hacia delante para IK limpio)
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        hip = Vector((sx * p.hip_x, p.hip_y, p.hip_z))
        knee = Vector((sx * p.hip_x * 0.96, p.knee_y, p.knee_z))
        ankle = Vector((sx * p.hip_x * 0.94, p.ankle_y, p.ankle_z))
        ball = Vector((sx * p.hip_x * 0.94, p.foot_ball_y, p.ankle_z * 0.34))
        toe = Vector((sx * p.hip_x * 0.94, p.foot_toe_y, p.ankle_z * 0.28))

        layout[f"{side}UpperLeg"] = (hip, knee, "Hips", fwd)
        layout[f"{side}LowerLeg"] = (knee, ankle, f"{side}UpperLeg", fwd)
        layout[f"{side}Foot"] = (ankle, ball, f"{side}LowerLeg", up)
        layout[f"{side}Toes"] = (ball, toe, f"{side}Foot", up)

    # Brazos en A-pose relajada + 5 dedos articulados
    drop = math.radians(p.arm_drop_deg)
    elbow_fwd = -0.022 if p.name == "adulto" else -0.018
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        sh_root = Vector((sx * p.shoulder_root_x, 0.0, p.upper_chest_z + (p.shoulder_z - p.upper_chest_z) * 0.45))
        sh_tip = Vector((sx * p.shoulder_x, 0.008, p.shoulder_z))

        ua_dir = Vector((sx * math.cos(drop), 0.012, -math.sin(drop))).normalized()
        elbow = sh_tip + ua_dir * p.upper_arm_len

        la_dir = Vector((sx * math.cos(drop + 0.06), elbow_fwd / p.lower_arm_len, -math.sin(drop + 0.06))).normalized()
        wrist = elbow + la_dir * p.lower_arm_len

        # Ejes de la mano en espacio mundo (dedos siguiendo la direccion del antebrazo con ligera caida)
        hand_axis = Vector((sx * math.cos(drop + 0.08), -0.08, -math.sin(drop + 0.08))).normalized()
        palm_in = Vector((-hand_axis.z * sx, -0.18, -hand_axis.x * sx)).normalized()
        # Aseguramos que palm_in apunte hacia el cuerpo / adelante
        palm_normal = hand_axis.cross(Vector((0.0, -1.0, 0.0))).normalized()
        if palm_normal.dot(Vector((-sx, -0.25, -0.2))) < 0:
            palm_normal = -palm_normal
        palm_side = palm_normal.cross(hand_axis).normalized()
        # Orientar palm_side hacia adelante (-Y)
        if palm_side.y > 0:
            palm_side = -palm_side
        palm_normal = hand_axis.cross(palm_side).normalized()
        if palm_normal.x * sx > 0:
            palm_normal = -palm_normal

        hand_tail = wrist + hand_axis * (p.hand_len * 0.52)

        layout[f"{side}Shoulder"] = (sh_root, sh_tip, "UpperChest", fwd)
        layout[f"{side}UpperArm"] = (sh_tip, elbow, f"{side}Shoulder", fwd)
        layout[f"{side}LowerArm"] = (elbow, wrist, f"{side}UpperArm", fwd)
        layout[f"{side}Hand"] = (wrist, hand_tail, f"{side}LowerArm", palm_normal)

        # Socket centrado en la palma (para agarrar moneda / objeto)
        sock_pos = wrist + hand_axis * (p.hand_len * 0.50) + palm_normal * (p.hand_width * 0.34)
        layout[f"Socket_Hand_{side[0]}"] = (sock_pos, sock_pos + palm_side * 0.04, f"{side}Hand", palm_normal)

        # Pulgar (en el lado anterior/pulgar = +palm_side)
        t0 = wrist + hand_axis * (p.hand_len * 0.12) + palm_side * (p.hand_width * 0.36) + palm_normal * (p.hand_width * 0.10)
        t_dir = (hand_axis * 0.62 + palm_side * 0.66 + palm_normal * 0.42).normalized()
        t1 = t0 + t_dir * (p.hand_len * 0.19)
        t2 = t1 + (t_dir * 0.85 + palm_normal * 0.30).normalized() * (p.hand_len * 0.16)
        t3 = t2 + (t_dir * 0.72 + palm_normal * 0.45).normalized() * (p.hand_len * 0.14)
        layout[f"{side}ThumbMetacarpal"] = (t0, t1, f"{side}Hand", palm_normal)
        layout[f"{side}ThumbProximal"] = (t1, t2, f"{side}ThumbMetacarpal", palm_normal)
        layout[f"{side}ThumbDistal"] = (t2, t3, f"{side}ThumbProximal", palm_normal)

        # Cuatro dedos (Indice, Corazon, Anular, Menique)
        finger_specs = (
            ("Index", 0.34, 0.53, 0.24, 0.17, 0.14),
            ("Middle", 0.11, 0.55, 0.26, 0.18, 0.15),
            ("Ring", -0.12, 0.53, 0.24, 0.17, 0.14),
            ("Little", -0.34, 0.49, 0.20, 0.14, 0.12),
        )
        for fname, lat_frac, base_frac, l1, l2, l3 in finger_specs:
            f0 = wrist + hand_axis * (p.hand_len * base_frac) + palm_side * (p.hand_width * lat_frac)
            f_dir1 = (hand_axis * 0.96 + palm_normal * 0.14).normalized()
            f_dir2 = (hand_axis * 0.90 + palm_normal * 0.32).normalized()
            f_dir3 = (hand_axis * 0.82 + palm_normal * 0.46).normalized()
            f1 = f0 + f_dir1 * (p.hand_len * l1)
            f2 = f1 + f_dir2 * (p.hand_len * l2)
            f3 = f2 + f_dir3 * (p.hand_len * l3)
            layout[f"{side}{fname}Proximal"] = (f0, f1, f"{side}Hand", palm_normal)
            layout[f"{side}{fname}Intermediate"] = (f1, f2, f"{side}{fname}Proximal", palm_normal)
            layout[f"{side}{fname}Distal"] = (f2, f3, f"{side}{fname}Intermediate", palm_normal)

    return layout


def create_armature(p: CharacterProportions, name: str = "Esqueleto") -> bpy.types.Object:
    """Crea la Armature con todos los huesos en el orden canonico y ejes alineados."""
    arm_data = bpy.data.armatures.new(name)
    arm_data.display_type = "STICK"
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj

    layout = compute_bone_layout(p)
    bpy.ops.object.mode_set(mode="EDIT")
    created: Dict[str, bpy.types.EditBone] = {}
    for bname in BONE_ORDER:
        head, tail, parent_name, z_hint = layout[bname]
        eb = arm_data.edit_bones.new(bname)
        eb.head = head
        eb.tail = tail
        if (tail - head).length < 0.005:
            eb.tail = head + Vector((0.0, 0.0, 0.03))
        eb.use_connect = False
        eb.use_deform = bname not in SOCKET_BONES
        if parent_name:
            eb.parent = created[parent_name]
        eb.align_roll(z_hint)
        created[bname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm_obj


# ---------------------------------------------------------------------------
# Skinning analitico suave y transferencia a vestuario
# ---------------------------------------------------------------------------

def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if abs(edge1 - edge0) < 1e-12:
        return 1.0 if x >= edge1 else 0.0
    if edge1 < edge0:
        return 1.0 - _smoothstep(edge1, edge0, x)
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _seg_t(pt: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
    ab = b - a
    len_sq = ab.length_squared
    if len_sq < 1e-10:
        return 0.0, (pt - a).length
    t = max(0.0, min(1.0, (pt - a).dot(ab) / len_sq))
    closest = a + ab * t
    return t, (pt - closest).length


def assign_body_skin_weights(
    mesh_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    p: CharacterProportions,
    part_hint: str = "body",
    override_bone_by_vert: Optional[Dict[int, str]] = None,
) -> None:
    """Asigna pesos suaves y normalizados (<=4 influencias) segun regiones anatomicas."""
    layout = compute_bone_layout(p)
    mesh = mesh_obj.data
    override_bone_by_vert = override_bone_by_vert or {}

    for bname in BONE_ORDER:
        if bname not in SOCKET_BONES and bname not in mesh_obj.vertex_groups:
            mesh_obj.vertex_groups.new(name=bname)

    def add_w(acc: Dict[str, float], name: str, w: float) -> None:
        if w > 1e-4:
            acc[name] = acc.get(name, 0.0) + w

    # Centros clave para articulaciones
    sh_l_h, sh_l_t, _, _ = layout["LeftShoulder"]
    ua_l_h, ua_l_t, _, _ = layout["LeftUpperArm"]
    la_l_h, la_l_t, _, _ = layout["LeftLowerArm"]
    ha_l_h, ha_l_t, _, _ = layout["LeftHand"]

    sh_r_h, sh_r_t, _, _ = layout["RightShoulder"]
    ua_r_h, ua_r_t, _, _ = layout["RightUpperArm"]
    la_r_h, la_r_t, _, _ = layout["RightLowerArm"]
    ha_r_h, ha_r_t, _, _ = layout["RightHand"]

    spine_z_cuts = [
        ("Hips", p.pelvis_z - 0.06, p.spine_z),
        ("Spine", p.spine_z, p.chest_z),
        ("Chest", p.chest_z, p.upper_chest_z),
        ("UpperChest", p.upper_chest_z, p.neck_z),
        ("Neck", p.neck_z, p.head_z),
        ("Head", p.head_z, p.head_top_z + 0.25),
    ]

    finger_bones_l = [b for b in BONE_ORDER if b.startswith("Left") and any(f in b for f in ("Thumb", "Index", "Middle", "Ring", "Little"))]
    finger_bones_r = [b for b in BONE_ORDER if b.startswith("Right") and any(f in b for f in ("Thumb", "Index", "Middle", "Ring", "Little"))]

    for v in mesh.vertices:
        co = v.co
        w: Dict[str, float] = {}

        if v.index in override_bone_by_vert:
            w[override_bone_by_vert[v.index]] = 1.0
        elif part_hint == "left_eye":
            w["LeftEye"] = 1.0
        elif part_hint == "right_eye":
            w["RightEye"] = 1.0
        elif part_hint == "jaw":
            w["Jaw"] = 1.0
        elif part_hint == "head_only":
            w["Head"] = 1.0
        else:
            # 1) Piernas vs Pelvis (nunca capturar manos laterales en A-pose)
            in_leg = co.z < p.hip_z + 0.04 and 0.015 < abs(co.x) < p.hip_x * 2.4
            if co.z < p.hip_z - 0.03 and abs(co.x) < p.hip_x * 2.4:
                in_leg = True

            # 2) Brazos vs Torso (distancia 3D real a brazo-antebrazo-mano-dedos, independiente de Z)
            sx = 1.0 if co.x >= 0.0 else -1.0
            side = "Left" if sx > 0 else "Right"
            sh_pos = sh_l_t if sx > 0 else sh_r_t
            elbow_pos = ua_l_t if sx > 0 else ua_r_t
            wrist_pos = la_l_t if sx > 0 else la_r_t
            hand_tip_pos = ha_l_t if sx > 0 else ha_r_t
            ua_dir = (elbow_pos - sh_pos).normalized()
            along_arm = (co - sh_pos).dot(ua_dir)

            fbones_check = finger_bones_l if sx > 0 else finger_bones_r
            d_finger_min = min(_seg_t(co, layout[fb][0], layout[fb][1])[1] for fb in fbones_check)
            _, d_ua_seg = _seg_t(co, sh_pos, elbow_pos)
            _, d_la_seg = _seg_t(co, elbow_pos, wrist_pos)
            _, d_ha_seg = _seg_t(co, wrist_pos, hand_tip_pos + (hand_tip_pos - wrist_pos) * 1.15)
            d_arm_min = min(d_ua_seg, d_la_seg, d_ha_seg)
            in_arm = (
                (d_arm_min < 0.095 and abs(co.x) > p.chest_rx * 0.72 and along_arm > -0.04)
                or (d_ha_seg < 0.095 and (co - wrist_pos).dot((hand_tip_pos - wrist_pos).normalized()) > -0.02)
                or (d_finger_min < 0.048)
            )

            if in_arm:
                # Comprobar primero cercania directa a cualquier hueso de dedo (incluyendo base del pulgar)
                fbones = finger_bones_l if sx > 0 else finger_bones_r
                best_list: List[Tuple[float, str]] = []
                for fb in fbones:
                    bh, bt, _, _ = layout[fb]
                    _, dist = _seg_t(co, bh, bt)
                    best_list.append((dist, fb))
                best_list.sort(key=lambda item: item[0])
                d0, b0 = best_list[0]
                d1, b1 = best_list[1]

                wrist_dir = (ha_l_t - ha_l_h).normalized() if sx > 0 else (ha_r_t - ha_r_h).normalized()
                along_hand = (co - wrist_pos).dot(wrist_dir)
                if d0 < 0.022 and along_hand > p.hand_len * 0.08:
                    ratio = _smoothstep(0.0, 0.014, d1 - d0)
                    add_w(w, b0, 0.60 + 0.40 * ratio)
                    add_w(w, b1, 0.40 * (1.0 - ratio))
                    if along_hand < p.hand_len * 0.42:
                        hand_mix = 0.35 * (1.0 - _smoothstep(p.hand_len * 0.08, p.hand_len * 0.44, along_hand))
                        add_w(w, f"{side}Hand", hand_mix)
                elif along_hand > 0.025:
                    add_w(w, f"{side}Hand", 1.0)
                elif along_hand > -0.02:
                    t_wr = _smoothstep(-0.02, 0.025, along_hand)
                    add_w(w, f"{side}Hand", t_wr)
                    add_w(w, f"{side}LowerArm", 1.0 - t_wr)
                else:
                    # Brazo / antebrazo / hombro / clavicula
                    t_ua, d_ua = _seg_t(co, sh_pos, elbow_pos)
                    t_la, d_la = _seg_t(co, elbow_pos, wrist_pos)
                    if along_arm < 0.045:
                        t_sh = _smoothstep(-0.030, 0.055, along_arm)
                        t_clav = _smoothstep(-0.095, -0.010, along_arm)
                        add_w(w, f"{side}UpperArm", t_sh)
                        add_w(w, f"{side}Shoulder", max(0.0, t_clav * (1.0 - t_sh) + 0.28 * (1.0 - abs(t_sh - 0.5) * 2.0)))
                        add_w(w, "UpperChest", max(0.0, 1.0 - t_clav))
                    elif (co - elbow_pos).dot((wrist_pos - elbow_pos).normalized()) < 0.035 and along_arm > p.upper_arm_len - 0.045:
                        # Zona codo
                        t_el = _smoothstep(p.upper_arm_len - 0.045, p.upper_arm_len + 0.040, along_arm)
                        add_w(w, f"{side}LowerArm", t_el)
                        add_w(w, f"{side}UpperArm", 1.0 - t_el)
                    elif d_ua < d_la:
                        add_w(w, f"{side}UpperArm", 1.0)
                    else:
                        add_w(w, f"{side}LowerArm", 1.0)

            elif in_leg:
                leg_side = "Left" if co.x >= 0.0 else "Right"
                # Mezcla suave con Hips en la ingle / cadera alta
                hip_blend = _smoothstep(p.hip_z - 0.075, p.hip_z + 0.045, co.z)
                # Evitar mezcla entre pierna izquierda y derecha cerca del plano medio
                if abs(co.x) < 0.025 and co.z > p.hip_z - 0.06:
                    hip_blend = max(hip_blend, 0.85)

                leg_w = 1.0 - hip_blend
                if hip_blend > 1e-4:
                    add_w(w, "Hips", hip_blend)

                if leg_w > 1e-4:
                    if co.z > p.knee_z + 0.045:
                        add_w(w, f"{leg_side}UpperLeg", leg_w)
                    elif co.z > p.knee_z - 0.045:
                        t_kn = _smoothstep(p.knee_z - 0.045, p.knee_z + 0.045, co.z)
                        add_w(w, f"{leg_side}UpperLeg", leg_w * t_kn)
                        add_w(w, f"{leg_side}LowerLeg", leg_w * (1.0 - t_kn))
                    elif co.z > p.ankle_z + 0.025:
                        add_w(w, f"{leg_side}LowerLeg", leg_w)
                    elif co.z > p.ankle_z - 0.028 and co.y > p.foot_ball_y + 0.03:
                        t_an = _smoothstep(p.ankle_z - 0.028, p.ankle_z + 0.025, co.z)
                        add_w(w, f"{leg_side}LowerLeg", leg_w * t_an)
                        add_w(w, f"{leg_side}Foot", leg_w * (1.0 - t_an))
                    elif co.y > p.foot_ball_y + 0.022:
                        add_w(w, f"{leg_side}Foot", leg_w)
                    else:
                        t_toe = _smoothstep(p.foot_ball_y + 0.022, p.foot_ball_y - 0.008, co.y)
                        add_w(w, f"{leg_side}Toes", leg_w * t_toe)
                        add_w(w, f"{leg_side}Foot", leg_w * (1.0 - t_toe))
            else:
                # Columna vertebral + cabeza + mandibula
                z = co.z
                assigned = False
                for idx, (bname, z0, z1) in enumerate(spine_z_cuts):
                    if z <= z1 or idx == len(spine_z_cuts) - 1:
                        margin = 0.045 if bname not in ("Neck", "Head") else 0.025
                        if idx < len(spine_z_cuts) - 1 and z > z1 - margin:
                            next_b = spine_z_cuts[idx + 1][0]
                            t_up = _smoothstep(z1 - margin, z1 + margin, z)
                            add_w(w, bname, 1.0 - t_up)
                            add_w(w, next_b, t_up)
                        elif idx > 0 and z < z0 + margin:
                            prev_b = spine_z_cuts[idx - 1][0]
                            t_up = _smoothstep(z0 - margin, z0 + margin, z)
                            add_w(w, bname, t_up)
                            add_w(w, prev_b, 1.0 - t_up)
                        else:
                            add_w(w, bname, 1.0)
                        assigned = True
                        break
                if not assigned:
                    add_w(w, "Hips", 1.0)

                # Mandibula inferior suave si forma parte de la malla principal
                if "Head" in w and co.z < p.mouth_z - 0.002 and co.y < p.jaw_pivot_y + 0.015 and co.z > p.head_z - 0.015:
                    jaw_w = _smoothstep(p.mouth_z, p.mouth_z - 0.028, co.z) * _smoothstep(p.jaw_pivot_y + 0.015, p.jaw_pivot_y - 0.025, co.y)
                    jaw_w = min(0.88, jaw_w)
                    if jaw_w > 0.05:
                        head_w = w["Head"]
                        w["Head"] = head_w * (1.0 - jaw_w)
                        add_w(w, "Jaw", head_w * jaw_w)

        # Limitar a max 4 influencias y normalizar
        if not w:
            w["Hips"] = 1.0
        top = sorted(w.items(), key=lambda kv: kv[1], reverse=True)[:4]
        total = sum(val for _, val in top)
        if total <= 1e-8:
            top = [("Hips", 1.0)]
            total = 1.0
        for bname, val in top:
            mesh_obj.vertex_groups[bname].add([v.index], val / total, "REPLACE")

    # Suavizado ligero en zonas de piel para dobleces limpios
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    try:
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.35, repeat=2, expand=0.0)
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


def transfer_weights_from_body(
    garment_obj: bpy.types.Object,
    body_obj: bpy.types.Object,
    smooth_repeat: int = 3,
) -> None:
    """Transfiere los pesos del cuerpo al vestuario por proximidad y suaviza."""
    for vg in body_obj.vertex_groups:
        if vg.name not in garment_obj.vertex_groups:
            garment_obj.vertex_groups.new(name=vg.name)

    mod = garment_obj.modifiers.new(name="WeightTransfer", type="DATA_TRANSFER")
    mod.object = body_obj
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"

    bpy.context.view_layer.objects.active = garment_obj
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    try:
        if smooth_repeat > 0:
            bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.45, repeat=smooth_repeat, expand=0.0)
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Solver de orientacion espacial e IK analitico de 2 huesos
# ---------------------------------------------------------------------------

def _orthonormal_basis_yz(y_dir: Vector, z_hint: Vector) -> Matrix:
    """Construye matriz 3x3 cuyas columnas son X, Y(eje hueso), Z(normal/frente)."""
    y = y_dir.normalized()
    z = z_hint - y * z_hint.dot(y)
    if z.length_squared < 1e-8:
        alt = Vector((1.0, 0.0, 0.0)) if abs(y.x) < 0.8 else Vector((0.0, 0.0, 1.0))
        z = alt - y * alt.dot(y)
    z.normalize()
    x = y.cross(z).normalized()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed()


def _solve_two_bone_ik(
    hip_pos: Vector,
    target_pos: Vector,
    pole_dir: Vector,
    len_upper: float,
    len_lower: float,
) -> Tuple[Vector, Vector]:
    """Devuelve (knee_pos, clamped_ankle_pos) usando ley de cosenos."""
    to_target = target_pos - hip_pos
    dist = to_target.length
    max_reach = (len_upper + len_lower) * 0.996
    min_reach = abs(len_upper - len_lower) + 0.02
    if dist < 1e-6:
        dir_t = Vector((0.0, 0.0, -1.0))
        dist = min_reach
    else:
        dir_t = to_target / dist
    dist = max(min_reach, min(max_reach, dist))
    clamped_target = hip_pos + dir_t * dist

    cos_a = max(-1.0, min(1.0, (len_upper * len_upper + dist * dist - len_lower * len_lower) / (2.0 * len_upper * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    bend = pole_dir - dir_t * pole_dir.dot(dir_t)
    if bend.length_squared < 1e-8:
        bend = Vector((0.0, -1.0, 0.0))
    bend.normalize()

    knee_pos = hip_pos + dir_t * (len_upper * cos_a) + bend * (len_upper * sin_a)
    return knee_pos, clamped_target


class RigPoser:
    """Helper de poses en espacio mundo sin gimbal lock para generar animaciones limpias."""

    def __init__(self, arm_obj: bpy.types.Object, p: CharacterProportions) -> None:
        self.arm = arm_obj
        self.p = p
        self.rest_local_rot: Dict[str, Matrix] = {}
        self.rest_world_rot: Dict[str, Matrix] = {}
        self.rest_head: Dict[str, Vector] = {}
        self.rest_parent: Dict[str, Optional[str]] = {}
        for bone in arm_obj.data.bones:
            self.rest_world_rot[bone.name] = bone.matrix_local.to_3x3().copy()
            self.rest_head[bone.name] = bone.head_local.copy()
            self.rest_parent[bone.name] = bone.parent.name if bone.parent else None
            if bone.parent:
                self.rest_local_rot[bone.name] = bone.parent.matrix_local.to_3x3().inverted() @ bone.matrix_local.to_3x3()
            else:
                self.rest_local_rot[bone.name] = bone.matrix_local.to_3x3().copy()

        self.len_upper_leg = (self.rest_head[f"LeftLowerLeg"] - self.rest_head[f"LeftUpperLeg"]).length
        self.len_lower_leg = (self.rest_head[f"LeftFoot"] - self.rest_head[f"LeftLowerLeg"]).length

    def reset_pose(self) -> None:
        for pb in self.arm.pose.bones:
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.scale = Vector((1.0, 1.0, 1.0))

    def set_bone_world_basis(
        self,
        bone_name: str,
        y_dir: Vector,
        z_hint: Vector,
        pose_world_rots: Dict[str, Matrix],
    ) -> None:
        desired = _orthonormal_basis_yz(y_dir, z_hint)
        parent = self.rest_parent[bone_name]
        r_parent = pose_world_rots[parent] if parent else Matrix.Identity(3)
        r_rest_local = self.rest_local_rot[bone_name]
        r_basis = r_rest_local.inverted() @ r_parent.inverted() @ desired
        pb = self.arm.pose.bones[bone_name]
        pb.rotation_quaternion = r_basis.to_quaternion()
        pose_world_rots[bone_name] = desired

    def set_bone_local_euler(
        self,
        bone_name: str,
        rx_deg: float,
        ry_deg: float,
        rz_deg: float,
        pose_world_rots: Dict[str, Matrix],
    ) -> None:
        """Aplica rotacion local en ejes del hueso de reposo (X=pitch, Y=twist, Z=roll/yaw)."""
        q = Quaternion((1.0, 0.0, 0.0, 0.0))
        if rx_deg:
            q = q @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(rx_deg))
        if ry_deg:
            q = q @ Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(ry_deg))
        if rz_deg:
            q = q @ Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(rz_deg))
        pb = self.arm.pose.bones[bone_name]
        pb.rotation_quaternion = q
        parent = self.rest_parent[bone_name]
        r_parent = pose_world_rots[parent] if parent else Matrix.Identity(3)
        pose_world_rots[bone_name] = r_parent @ self.rest_local_rot[bone_name] @ q.to_matrix()

    def apply_hips(
        self,
        hips_delta_world: Vector,
        hips_pitch_deg: float,
        hips_yaw_deg: float,
        hips_roll_deg: float,
        pose_world_rots: Dict[str, Matrix],
    ) -> Vector:
        """Posiciona y rota Hips y devuelve su nueva posicion mundo."""
        pose_world_rots["Root"] = self.rest_world_rot["Root"].copy()
        pb = self.arm.pose.bones["Hips"]
        pb.location = self.rest_world_rot["Hips"].inverted() @ hips_delta_world

        # Construimos orientacion mundo de Hips partiendo del reposo + yaw(Z), pitch(X), roll(Y)
        rot_world = (
            Matrix.Rotation(math.radians(hips_yaw_deg), 3, "Z")
            @ Matrix.Rotation(math.radians(hips_roll_deg), 3, "Y")
            @ Matrix.Rotation(math.radians(hips_pitch_deg), 3, "X")
        )
        desired = rot_world @ self.rest_world_rot["Hips"]
        r_basis = self.rest_local_rot["Hips"].inverted() @ pose_world_rots["Root"].inverted() @ desired
        pb.rotation_quaternion = r_basis.to_quaternion()
        pose_world_rots["Hips"] = desired
        return self.rest_head["Hips"] + hips_delta_world

    def solve_leg_planted(
        self,
        side: str,
        hips_world_pos: Vector,
        hips_world_rot: Matrix,
        foot_ball_xy: Tuple[float, float],
        foot_yaw_deg: float,
        foot_pitch_deg: float,
        lift_z: float,
        toe_bend_deg: float,
        pose_world_rots: Dict[str, Matrix],
        knee_out_deg: float = 4.0,
    ) -> None:
        """Coloca pierna por IK manteniendo planta/tacon/puntera exactamente sobre Z = lift_z."""
        sx = 1.0 if side == "Left" else -1.0
        hip_offset_rest = self.rest_head[f"{side}UpperLeg"] - self.rest_head["Hips"]
        hip_world = hips_world_pos + (hips_world_rot @ self.rest_world_rot["Hips"].inverted() @ hip_offset_rest)

        # Vector desde el tobillo hacia la bola del pie en reposo
        ankle_rest = self.rest_head[f"{side}Foot"]
        ball_rest = self.rest_head[f"{side}Toes"]
        ball_from_ankle_local = Vector((0.0, ball_rest.y - ankle_rest.y, ball_rest.z - ankle_rest.z))

        yaw_rad = math.radians(foot_yaw_deg)
        pitch_rad = math.radians(foot_pitch_deg)
        fwd_horiz = Vector((-math.sin(yaw_rad), -math.cos(yaw_rad), 0.0)).normalized()
        left_horiz = Vector((math.cos(yaw_rad), -math.sin(yaw_rad), 0.0)).normalized()

        # Vector del pie en el plano (fwd_horiz, +Z): pitch_rad > 0 sube puntera (apoya talon), < 0 sube talon (apoya bola)
        ball_z_rest = ball_rest.z
        ankle_z_rest = self.p.ankle_z
        heel_back = self.p.foot_heel_y - ankle_rest.y  # positivo (+Y atras)
        ball_fwd = ankle_rest.y - ball_rest.y         # positivo (-Y adelante)
        bone_u = ball_z_rest - ankle_z_rest           # negativo (tobillo -> bola)

        cos_p = math.cos(pitch_rad)
        sin_p = math.sin(pitch_rad)
        foot_dir = (
            fwd_horiz * (ball_fwd * cos_p - bone_u * sin_p)
            + Vector((0.0, 0.0, ball_fwd * sin_p + bone_u * cos_p))
        ).normalized()
        foot_up = foot_dir.cross(left_horiz).normalized()

        if pitch_rad >= 0.0:
            # Contacto de talon o pie plano: mantener la suela del talon en Z = lift_z
            ankle_z = lift_z - (-heel_back * sin_p - ankle_z_rest * cos_p)
        else:
            # Empuje con puntera / talon levantado: mantener la suela bajo la bola en Z = lift_z
            ankle_z = lift_z - (ball_fwd * sin_p - ankle_z_rest * cos_p)

        ball_horiz_dist = ball_fwd * cos_p - bone_u * sin_p
        ankle_xy = Vector((foot_ball_xy[0], foot_ball_xy[1])) - Vector((fwd_horiz.x, fwd_horiz.y)) * ball_horiz_dist
        ankle_world = Vector((ankle_xy.x, ankle_xy.y, ankle_z))

        pole = (fwd_horiz + left_horiz * (sx * math.sin(math.radians(knee_out_deg)))).normalized()
        knee_world, ankle_clamped = _solve_two_bone_ik(
            hip_world, ankle_world, pole, self.len_upper_leg, self.len_lower_leg
        )

        self.set_bone_world_basis(f"{side}UpperLeg", knee_world - hip_world, pole, pose_world_rots)
        self.set_bone_world_basis(f"{side}LowerLeg", ankle_clamped - knee_world, pole, pose_world_rots)
        self.set_bone_world_basis(f"{side}Foot", foot_dir, foot_up, pose_world_rots)

        toe_rest = self.rest_head[f"{side}Toes"]
        toe_tip_y = self.p.foot_toe_y
        toe_rest_pitch = math.atan2(ankle_z_rest * 0.28 - ball_z_rest, ball_rest.y - toe_tip_y)
        toe_pitch = math.radians(toe_bend_deg) + toe_rest_pitch
        toe_dir = (fwd_horiz * math.cos(toe_pitch) + Vector((0.0, 0.0, math.sin(toe_pitch)))).normalized()
        toe_up = toe_dir.cross(left_horiz).normalized()
        self.set_bone_world_basis(f"{side}Toes", toe_dir, toe_up, pose_world_rots)

    def keyframe_all(self, frame: int, key_hips_loc: bool = True) -> None:
        if key_hips_loc:
            self.arm.pose.bones["Hips"].keyframe_insert("location", frame=frame)
        for bname in BONE_ORDER:
            if bname == "Root":
                continue
            self.arm.pose.bones[bname].keyframe_insert("rotation_quaternion", frame=frame)


def _new_action_and_nla(arm_obj: bpy.types.Object, name: str) -> bpy.types.Action:
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm_obj.animation_data.action = act
    return act


def _finalize_action_to_nla(arm_obj: bpy.types.Object, act: bpy.types.Action, interpolation: str = "BEZIER") -> None:
    """Ajusta interpolacion en el channelbag de Blender 5.0 y guarda la accion en un NLA track."""
    cbag = anim_utils.animdata_get_channelbag_for_assigned_slot(arm_obj.animation_data)
    if cbag is not None:
        for fc in cbag.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = interpolation
                if interpolation == "BEZIER":
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"

    trk = arm_obj.animation_data.nla_tracks.new()
    trk.name = act.name
    frame_start = int(act.frame_range[0]) if act.frame_range[1] > act.frame_range[0] else 1
    trk.strips.new(act.name, frame_start, act)
    trk.mute = True
    arm_obj.animation_data.action = None


def _pose_spine_chain(
    poser: RigPoser,
    pose_rots: Dict[str, Matrix],
    spine_euler: Tuple[float, float, float],
    chest_euler: Tuple[float, float, float],
    upper_chest_euler: Tuple[float, float, float],
    neck_euler: Tuple[float, float, float],
    head_euler: Tuple[float, float, float],
) -> None:
    poser.set_bone_local_euler("Spine", *spine_euler, pose_rots)
    poser.set_bone_local_euler("Chest", *chest_euler, pose_rots)
    poser.set_bone_local_euler("UpperChest", *upper_chest_euler, pose_rots)
    poser.set_bone_local_euler("Neck", *neck_euler, pose_rots)
    poser.set_bone_local_euler("Head", *head_euler, pose_rots)
    poser.set_bone_local_euler("Jaw", 0.0, 0.0, 0.0, pose_rots)
    poser.set_bone_local_euler("LeftEye", 0.0, 0.0, 0.0, pose_rots)
    poser.set_bone_local_euler("RightEye", 0.0, 0.0, 0.0, pose_rots)


def _pose_relaxed_arm(
    poser: RigPoser,
    pose_rots: Dict[str, Matrix],
    side: str,
    sh_elev_deg: float,
    ua_fwd_deg: float,
    ua_out_deg: float,
    ua_twist_deg: float,
    elbow_flex_deg: float,
    forearm_sup_deg: float,
    wrist_ext_deg: float,
    wrist_dev_deg: float,
    finger_curl: float = 0.25,
    thumb_curl: float = 0.20,
) -> None:
    """Orienta el brazo en espacio mundo de forma intuitiva y simetrica."""
    sx = 1.0 if side == "Left" else -1.0
    chest_rot = pose_rots.get("UpperChest", Matrix.Identity(3)) @ poser.rest_world_rot["UpperChest"].inverted()

    # Clavicula ligera elevacion/protraccion
    poser.set_bone_local_euler(f"{side}Shoulder", 0.0, 0.0, sx * sh_elev_deg, pose_rots)

    # Brazo: out_deg respecto a vertical abajo (-Z), luego fwd_deg hacia -Y
    out_rad = math.radians(ua_out_deg)
    fwd_rad = math.radians(ua_fwd_deg)
    ua_local = Vector((
        sx * math.sin(out_rad) * math.cos(fwd_rad),
        -math.sin(fwd_rad),
        -math.cos(out_rad) * math.cos(fwd_rad),
    )).normalized()
    ua_dir = (chest_rot @ ua_local).normalized()

    # Vector adelante del brazo (para eje de flexion de codo)
    fwd_ref = (chest_rot @ Vector((0.0, -1.0, 0.0))).normalized()
    # Twist interno/externo del humero
    twist_q = Quaternion(ua_dir, math.radians(sx * ua_twist_deg))
    ua_z = (twist_q @ fwd_ref).normalized()
    poser.set_bone_world_basis(f"{side}UpperArm", ua_dir, ua_z, pose_rots)

    # Antebrazo: flexiona elbow_flex_deg desde ua_dir hacia ua_z (adelante/arriba)
    bend_axis = ua_dir.cross(ua_z).normalized()
    la_dir = (Quaternion(bend_axis, math.radians(elbow_flex_deg)) @ ua_dir).normalized()
    la_z = (Quaternion(bend_axis, math.radians(elbow_flex_deg)) @ ua_z).normalized()
    poser.set_bone_world_basis(f"{side}LowerArm", la_dir, la_z, pose_rots)

    # Mano: palma mirando hacia dentro (sx * -1 en X) + supinacion (forearm_sup_deg > 0 gira palma arriba)
    palm_in = (la_dir.cross(la_z)).normalized()
    if palm_in.dot(chest_rot @ Vector((-sx, 0.0, 0.0))) < 0.0:
        palm_in = -palm_in
    sup_q = Quaternion(la_dir, math.radians(-sx * forearm_sup_deg))
    palm_normal = (sup_q @ palm_in).normalized()
    hand_side = (palm_normal.cross(la_dir)).normalized()
    if hand_side.dot(la_z) < 0.0:
        hand_side = -hand_side

    hand_dir = (
        Quaternion(hand_side, math.radians(wrist_ext_deg))
        @ Quaternion(palm_normal, math.radians(wrist_dev_deg))
        @ la_dir
    ).normalized()
    poser.set_bone_world_basis(f"{side}Hand", hand_dir, palm_normal, pose_rots)

    # Pulgar (metacarpo en oposicion + flexion proximal/distal)
    poser.set_bone_local_euler(f"{side}ThumbMetacarpal", 14.0 * thumb_curl, sx * -10.0 * thumb_curl, 0.0, pose_rots)
    poser.set_bone_local_euler(f"{side}ThumbProximal", 36.0 * thumb_curl, 0.0, 0.0, pose_rots)
    poser.set_bone_local_euler(f"{side}ThumbDistal", 32.0 * thumb_curl, 0.0, 0.0, pose_rots)
    # 4 dedos (+X gira +Y hacia +Z = palm_normal)
    for fname, mul in (("Index", 0.90), ("Middle", 1.0), ("Ring", 1.08), ("Little", 1.15)):
        c = finger_curl * mul
        poser.set_bone_local_euler(f"{side}{fname}Proximal", 58.0 * c, 0.0, 0.0, pose_rots)
        poser.set_bone_local_euler(f"{side}{fname}Intermediate", 66.0 * c, 0.0, 0.0, pose_rots)
        poser.set_bone_local_euler(f"{side}{fname}Distal", 42.0 * c, 0.0, 0.0, pose_rots)


def build_base_animations(arm_obj: bpy.types.Object, p: CharacterProportions) -> List[str]:
    """Genera las 6 acciones base editables a 30 fps para la base dada."""
    bpy.context.scene.render.fps = 30
    poser = RigPoser(arm_obj, p)

    stance_x = p.hip_x * 1.12
    stance_y = p.foot_ball_y
    stance_yaw = 5.5

    # ------------------------------------------------------------------
    # 1. peso_pie_a_pie (108 frames / 3.6 s, bucle limpio)
    # ------------------------------------------------------------------
    act1 = _new_action_and_nla(arm_obj, "peso_pie_a_pie")
    n1 = 108
    for f in range(1, n1 + 1, 3):
        u = (f - 1) / (n1 - 1)
        phase = u * math.tau
        shift = math.sin(phase)          # +1 peso izq (+X), -1 peso der (-X)
        shift_lag = math.sin(phase - 0.35)
        breath = math.sin(phase * 2.0)

        poser.reset_pose()
        pose_rots: Dict[str, Matrix] = {}
        hip_x = shift * p.hip_sway * 1.55
        hip_z = -0.018 - 0.008 * abs(shift)
        hip_roll = -shift * 4.2
        hip_yaw = -shift_lag * 3.5
        hip_pitch = 2.0 + 1.2 * breath
        hips_pos = poser.apply_hips(Vector((hip_x, -0.005, hip_z)), hip_pitch, hip_yaw, hip_roll, pose_rots)

        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x, stance_y), stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x, stance_y), -stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)

        _pose_spine_chain(
            poser,
            pose_rots,
            spine_euler=(1.5 + 0.8 * breath, shift_lag * 2.0, shift * 2.2),
            chest_euler=(1.0 + 1.0 * breath, shift_lag * 1.8, shift * 1.8),
            upper_chest_euler=(-0.5, 0.0, shift * 1.0),
            neck_euler=(-1.2, -shift_lag * 2.5, -shift * 1.5),
            head_euler=(-1.5 - 0.8 * breath, -shift_lag * 4.0, -shift * 1.8),
        )
        _pose_relaxed_arm(poser, pose_rots, "Left", -2.0, 3.0 + 3.5 * shift_lag, 9.0 + 2.5 * shift, 0.0, 12.0 - 3.0 * shift, 0.0, 0.0, 0.0, 0.28, 0.22)
        _pose_relaxed_arm(poser, pose_rots, "Right", -2.0, 3.0 - 3.5 * shift_lag, 9.0 - 2.5 * shift, 0.0, 12.0 + 3.0 * shift, 0.0, 0.0, 0.0, 0.28, 0.22)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act1, "BEZIER")

    # ------------------------------------------------------------------
    # 2. caminar_pasos (90 frames / 3.0 s, 4 pasos desde reposo a parada)
    # ------------------------------------------------------------------
    act2 = _new_action_and_nla(arm_obj, "caminar_pasos")
    n2 = 90
    S = p.stride_len * 0.80

    def foot_traj(t_norm: float, intervals: List[Tuple[float, float, float, float]]) -> Tuple[float, float, float, float]:
        """Devuelve (y_ball, z_lift, pitch_deg, toe_deg) para un pie en t_norm in [0,1]."""
        y_pos = stance_y
        for t0, t1, y0, y1 in intervals:
            if t_norm < t0:
                return y_pos, 0.0, 0.0, 0.0
            if t0 <= t_norm <= t1:
                u = (t_norm - t0) / (t1 - t0)
                if u < 0.16:
                    k = u / 0.16
                    # Empuje con bola plantada en y0: talon sube, dedos planos en suelo
                    return y0, 0.0, -14.0 * k, 0.0
                if u < 0.84:
                    v = (u - 0.16) / 0.68
                    v_smooth = v * v * (3.0 - 2.0 * v)
                    y_cur = y0 + (y1 - y0) * v_smooth
                    lift = p.step_lift * math.sin(v * math.pi)
                    pitch = -14.0 * (1.0 - v) + 18.0 * v
                    return y_cur, lift, pitch, max(0.0, pitch * 0.45)
                k = (u - 0.84) / 0.16
                # Recepcion de talon en y1 hasta apoyo plano
                return y1, 0.0, 18.0 * (1.0 - k), 0.0
            y_pos = y1
        return y_pos, 0.0, 0.0, 0.0

    left_steps = [(0.10, 0.30, stance_y, stance_y - S), (0.50, 0.70, stance_y - S, stance_y - 3.0 * S)]
    right_steps = [(0.30, 0.50, stance_y, stance_y - 2.0 * S), (0.70, 0.88, stance_y - 2.0 * S, stance_y - 3.0 * S)]

    for f in range(1, n2 + 1, 2):
        u = (f - 1) / (n2 - 1)
        ly, lz, lpitch, ltoe = foot_traj(u, left_steps)
        ry, rz, rpitch, rtoe = foot_traj(u, right_steps)

        com_y = 0.5 * (ly + ry) - stance_y
        lat = 0.0
        if 0.06 <= u < 0.30:
            lat = -math.sin(((u - 0.06) / 0.24) * math.pi)
        elif 0.30 <= u < 0.50:
            lat = math.sin(((u - 0.30) / 0.20) * math.pi)
        elif 0.50 <= u < 0.70:
            lat = -math.sin(((u - 0.50) / 0.20) * math.pi)
        elif 0.70 <= u < 0.90:
            lat = math.sin(((u - 0.70) / 0.20) * math.pi)

        # Mantener caderas ligeramente flexionadas para evitar hiperextension de la pierna retrasada
        walk_env = math.sin(min(1.0, max(0.0, (u - 0.05) / 0.88)) * math.pi) if 0.05 < u < 0.93 else 0.0
        bob = -0.020 - 0.032 * walk_env - 0.014 * abs(math.sin(u * math.pi * 4.0)) * walk_env
        swing_arm = (ry - ly) / max(S, 0.1)

        poser.reset_pose()
        pose_rots = {}
        hips_pos = poser.apply_hips(
            Vector((lat * p.hip_sway, com_y, bob)),
            3.5 if 0.08 < u < 0.88 else 1.5,
            swing_arm * 6.0,
            -lat * 3.5,
            pose_rots,
        )

        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x, ly), 2.5, lpitch, lz, ltoe, pose_rots, knee_out_deg=3.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x, ry), -2.5, rpitch, rz, rtoe, pose_rots, knee_out_deg=3.0)

        _pose_spine_chain(
            poser,
            pose_rots,
            spine_euler=(2.5, -swing_arm * 3.0, lat * 2.0),
            chest_euler=(1.5, -swing_arm * 4.0, lat * 1.5),
            upper_chest_euler=(0.0, -swing_arm * 2.5, 0.0),
            neck_euler=(-2.0, swing_arm * 4.0, -lat * 1.5),
            head_euler=(-1.5, swing_arm * 4.0, -lat * 1.5),
        )
        _pose_relaxed_arm(poser, pose_rots, "Left", -2.0, 4.0 - swing_arm * 22.0, 8.0, 0.0, max(6.0, 14.0 - swing_arm * 12.0), 0.0, 0.0, 0.0, 0.30, 0.22)
        _pose_relaxed_arm(poser, pose_rots, "Right", -2.0, 4.0 + swing_arm * 22.0, 8.0, 0.0, max(6.0, 14.0 + swing_arm * 12.0), 0.0, 0.0, 0.0, 0.30, 0.22)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act2, "BEZIER")

    # ------------------------------------------------------------------
    # 3. coger_y_mostrar (96 frames / 3.2 s)
    # ------------------------------------------------------------------
    act3 = _new_action_and_nla(arm_obj, "coger_y_mostrar")
    # (frame, hx, hy, hz, hyaw, spine_e, ua_fwd, ua_out, ua_twist, elbow_flex, sup_deg, wrist_ext, grip_r, head_e)
    keyframes_coger = [
        (1,  0.0,   0.0,    -0.018,  0.0,  (1.5, 0.0, 0.0),    4.0,  9.0,   0.0, 12.0,  0.0,  0.0, 0.26, (-1.0, 0.0, 0.0)),
        (14, -0.025,-0.010, -0.030, -8.0,  (6.0, -6.0, -2.0), 34.0, 14.0, -10.0, 26.0, 10.0, -8.0, 0.05, (6.0, -10.0, 0.0)),
        (26, -0.028,-0.020, -0.036, -12.0, (10.0,-8.0, -2.0), 50.0, 16.0, -14.0, 32.0, 18.0, -6.0, 0.02, (10.0, -14.0, 0.0)),
        (36, -0.022,-0.015, -0.032, -9.0,  (7.0, -6.0, -1.5), 46.0, 15.0, -12.0, 38.0, 22.0,  4.0, 0.86, (8.0, -12.0, 0.0)),
        (56, 0.015, 0.005,  -0.016,  5.0,  (-2.5, 4.0, 1.5),  52.0, 22.0,   8.0, 62.0, 74.0,  6.0, 0.88, (2.0, -6.0, -2.0)),
        (78, 0.018, 0.006,  -0.015,  6.0,  (-3.0, 4.5, 1.8),  50.0, 22.0,  10.0, 66.0, 76.0,  8.0, 0.88, (1.0, -5.0, -2.0)),
        (96, 0.0,   0.0,    -0.018,  0.0,  (1.5, 0.0, 0.0),    4.0,  9.0,   0.0, 12.0,  0.0,  0.0, 0.26, (-1.0, 0.0, 0.0)),
    ]
    for f, hx, hy, hz, hyaw, sp_e, ua_f, ua_o, ua_t, el_fl, sup, wr_e, grip_r, hd_e in keyframes_coger:
        poser.reset_pose()
        pose_rots = {}
        hips_pos = poser.apply_hips(Vector((hx, hy, hz)), sp_e[0] * 0.3, hyaw, -hx * 85.0, pose_rots)
        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x, stance_y), stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x, stance_y), -stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        _pose_spine_chain(
            poser,
            pose_rots,
            spine_euler=sp_e,
            chest_euler=(sp_e[0] * 0.6, sp_e[1] * 0.7, sp_e[2] * 0.5),
            upper_chest_euler=(0.0, sp_e[1] * 0.3, 0.0),
            neck_euler=(hd_e[0] * 0.4, hd_e[1] * 0.4, hd_e[2] * 0.4),
            head_euler=hd_e,
        )
        _pose_relaxed_arm(poser, pose_rots, "Left", -2.0, 2.0, 10.0, 0.0, 14.0, 0.0, 0.0, 0.0, 0.30, 0.24)
        _pose_relaxed_arm(poser, pose_rots, "Right", 2.0, ua_f, ua_o, ua_t, el_fl, sup, wr_e, 0.0, grip_r, grip_r * 0.85)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act3, "BEZIER")

    # ------------------------------------------------------------------
    # 4. pose_sentado (12 frames, postura de prueba para rodillas/caderas/ropa)
    # ------------------------------------------------------------------
    act4 = _new_action_and_nla(arm_obj, "pose_sentado")
    seat_z = p.knee_z * 0.92
    for f in (1, 12):
        poser.reset_pose()
        pose_rots = {}
        hips_pos = poser.apply_hips(Vector((0.0, 0.04, seat_z - p.pelvis_z)), -6.0, 0.0, 0.0, pose_rots)
        foot_fwd_y = -p.hip_z * 0.38
        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x * 1.15, foot_fwd_y), 7.0, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=7.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x * 1.15, foot_fwd_y), -7.0, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=7.0)
        _pose_spine_chain(poser, pose_rots, (6.0, 0.0, 0.0), (5.0, 0.0, 0.0), (2.0, 0.0, 0.0), (-4.0, 0.0, 0.0), (-3.0, 0.0, 0.0))
        _pose_relaxed_arm(poser, pose_rots, "Left", -2.0, 26.0, 8.0, -10.0, 46.0, -15.0, 0.0, 0.0, 0.35, 0.25)
        _pose_relaxed_arm(poser, pose_rots, "Right", -2.0, 26.0, 8.0, -10.0, 46.0, -15.0, 0.0, 0.0, 0.35, 0.25)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act4, "LINEAR")

    # ------------------------------------------------------------------
    # 5. pose_antes_salto (12 frames, raquero inclinado antes del salto)
    # ------------------------------------------------------------------
    act5 = _new_action_and_nla(arm_obj, "pose_antes_salto")
    for f in (1, 12):
        poser.reset_pose()
        pose_rots = {}
        hips_pos = poser.apply_hips(Vector((0.0, 0.03, -0.145)), 34.0, 0.0, 0.0, pose_rots)
        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x * 0.92, stance_y + 0.02), 3.0, -14.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x * 0.92, stance_y + 0.02), -3.0, -14.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        _pose_spine_chain(poser, pose_rots, (16.0, 0.0, 0.0), (14.0, 0.0, 0.0), (8.0, 0.0, 0.0), (-26.0, 0.0, 0.0), (-28.0, 0.0, 0.0))
        _pose_relaxed_arm(poser, pose_rots, "Left", 4.0, -44.0, 18.0, 10.0, 20.0, 0.0, 0.0, 0.0, 0.35, 0.25)
        _pose_relaxed_arm(poser, pose_rots, "Right", 4.0, -44.0, 18.0, 10.0, 20.0, 0.0, 0.0, 0.0, 0.35, 0.25)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act5, "LINEAR")

    # ------------------------------------------------------------------
    # 6. pose_moneda_dientes (12 frames, cabeza alzada y mandibula mordiendo moneda)
    # ------------------------------------------------------------------
    act6 = _new_action_and_nla(arm_obj, "pose_moneda_dientes")
    for f in (1, 12):
        poser.reset_pose()
        pose_rots = {}
        hips_pos = poser.apply_hips(Vector((0.015, 0.0, -0.022)), -2.0, 6.0, -2.0, pose_rots)
        poser.solve_leg_planted("Left", hips_pos, pose_rots["Hips"], (stance_x, stance_y), stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        poser.solve_leg_planted("Right", hips_pos, pose_rots["Hips"], (-stance_x, stance_y), -stance_yaw, 0.0, 0.0, 0.0, pose_rots, knee_out_deg=5.0)
        _pose_spine_chain(poser, pose_rots, (-2.0, -4.0, 1.5), (-3.0, -4.0, 1.0), (-2.0, 0.0, 0.0), (-5.0, -6.0, -1.0), (-8.0, -6.0, -2.0))
        poser.set_bone_local_euler("Jaw", 5.0, 0.0, 0.0, pose_rots)
        _pose_relaxed_arm(poser, pose_rots, "Left", -2.0, 6.0, 13.0, 0.0, 24.0, 0.0, 0.0, 0.0, 0.45, 0.35)
        _pose_relaxed_arm(poser, pose_rots, "Right", -2.0, 10.0, 13.0, 0.0, 28.0, 0.0, 0.0, 0.0, 0.45, 0.35)
        poser.keyframe_all(f)
    _finalize_action_to_nla(arm_obj, act6, "LINEAR")

    poser.reset_pose()
    return [act1.name, act2.name, act3.name, act4.name, act5.name, act6.name]
