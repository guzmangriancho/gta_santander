"""Verificacion automatizada binaria (.glb) y cinematica (.blend) del Pack 01.

Modos:
  - Python puro (valida estructura binaria glTF, paridad de huesos, pesos, morphs, animaciones y props):
      python verify_pack.py
  - Blender headless (valida ademas contacto de pies en Z=0 y deriva minima en animaciones):
      blender --background --python verify_pack.py -- --kinematics
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
PACK_DIR = SCRIPT_DIR.parent
REPO_ROOT = PACK_DIR.parents[2]
GAME_PACK_DIR = REPO_ROOT / "game" / "santander_stories" / "pack_01_raqueros"
BLEND_DIR = PACK_DIR / "blend"

EXPECTED_ANIMS = (
    "peso_pie_a_pie",
    "caminar_pasos",
    "coger_y_mostrar",
    "pose_sentado",
    "pose_antes_salto",
    "pose_moneda_dientes",
)

EXPECTED_HAIRS = (
    "pelo_corto_despeinado",
    "pelo_corto_peinado",
    "pelo_media_melena",
    "pelo_coleta",
    "pelo_rizado",
    "pelo_rapado",
)

EXPECTED_HATS = (
    "gorro_boina_epoca",
    "gorro_gorra_marinera",
    "gorro_gorra_actual",
    "gorro_gorro_lana",
)

EXPECTED_TOPS = (
    "ropa_epoca_camisa_muelle",
    "ropa_actual_camiseta",
    "ropa_actual_sudadera",
    "ropa_actual_chaqueta_nautica",
)

EXPECTED_BOTTOMS = (
    "ropa_epoca_pantalon_remangado",
    "ropa_actual_pantalon_vaquero",
    "ropa_actual_pantalon_corto",
    "ropa_actual_falda_paseo",
)

EXPECTED_BODY_MORPHS = (
    "silueta_delgada",
    "silueta_robusta",
    "silueta_hombros_anchos",
    "silueta_cadera_suave",
    "cara_ancha",
    "cara_alargada",
    "nariz_respingona",
    "nariz_prominente",
    "cejas_marcadas",
    "mejillas_llenas",
    "expr_sonrisa",
    "expr_ceno",
    "expr_sorpresa",
    "expr_parpadeo",
    "expr_boca_abierta",
    "expr_morder_moneda",
    "ocultar_torso_bajo_ropa",
    "ocultar_piernas_bajo_ropa",
)


def load_glb(path: Path) -> Tuple[Dict[str, Any], bytes]:
    raw = path.read_bytes()
    magic, version, total_len = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and version == 2, f"GLB invalido: {path}"
    offset = 12
    gltf_json: Dict[str, Any] = {}
    bin_chunk = b""
    while offset < len(raw):
        clen, ctype = struct.unpack_from("<II", raw, offset)
        cdata = raw[offset + 8 : offset + 8 + clen]
        if ctype == 0x4E4F534A:
            gltf_json = json.loads(cdata.decode("utf-8"))
        elif ctype == 0x004E4942:
            bin_chunk = cdata
        offset += 8 + clen
    return gltf_json, bin_chunk


def read_accessor(gltf: Dict[str, Any], bin_chunk: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    comp_map = {
        5120: np.int8,
        5121: np.uint8,
        5122: np.int16,
        5123: np.uint16,
        5125: np.uint32,
        5126: np.float32,
    }
    type_counts = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    dtype = np.dtype(comp_map[acc["componentType"]])
    n_comp = type_counts[acc["type"]]
    count = acc["count"]
    byte_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 0)
    elem_bytes = dtype.itemsize * n_comp

    if stride and stride != elem_bytes:
        arr = np.empty((count, n_comp), dtype=dtype)
        for i in range(count):
            start = byte_off + i * stride
            arr[i] = np.frombuffer(bin_chunk, dtype=dtype, count=n_comp, offset=start)
    else:
        arr = np.frombuffer(bin_chunk, dtype=dtype, count=count * n_comp, offset=byte_off).reshape((count, n_comp))

    if acc.get("normalized", False) and acc["componentType"] in (5121, 5123):
        max_v = 255.0 if acc["componentType"] == 5121 else 65535.0
        return arr.astype(np.float32) / max_v
    return arr.astype(np.float32) if dtype == np.float32 else arr


def verify_character_glb(path: Path, expected_height_range: Tuple[float, float], is_child: bool) -> Dict[str, Any]:
    g, b = load_glb(path)
    nodes = g.get("nodes", [])
    skins = g.get("skins", [])
    meshes = g.get("meshes", [])
    anims = g.get("animations", [])

    assert len(skins) == 1, f"{path.name}: esperado 1 skin, hay {len(skins)}"
    joints = skins[0]["joints"]
    joint_names = [nodes[j]["name"] for j in joints]
    assert len(joint_names) == 60, f"{path.name}: esperados 60 huesos, hay {len(joint_names)}"

    # Construir mapa de padres entre nodos
    parent_of: Dict[int, int] = {}
    for ni, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parent_of[ch] = ni
    joint_hierarchy = [(nodes[j]["name"], nodes[parent_of[j]]["name"] if j in parent_of else None) for j in joints]

    for sock in ("Socket_Hand_R", "Socket_Hand_L", "Socket_Mouth", "Socket_Head", "Head"):
        assert sock in joint_names, f"{path.name}: falta hueso/socket {sock}"

    # Comprobar Head children (pelos y gorros)
    head_idx = joints[joint_names.index("Head")]
    head_child_names = {nodes[c].get("name", "") for c in nodes[head_idx].get("children", [])}
    for hname in EXPECTED_HAIRS + EXPECTED_HATS:
        assert hname in head_child_names, f"{path.name}: {hname} no esta emparentado a Head (hijos={head_child_names})"

    # Comprobar mallas, pesos, morphs y altura de Cuerpo
    meshes_by_name = {m.get("name", ""): m for m in meshes}
    expected_garments = list(EXPECTED_TOPS) + list(EXPECTED_BOTTOMS) + ["calzado_epoca_alpargatas", "calzado_actual_zapatillas"]
    expected_garments.append("ropa_epoca_chaqueton_muergo" if is_child else "ropa_epoca_chaqueton")
    if is_child:
        expected_garments.append("ropa_epoca_calzon_bano")

    for req_m in ["Cuerpo"] + expected_garments:
        assert req_m in meshes_by_name, f"{path.name}: falta malla {req_m}"

    # Validar pesos de skinning en Cuerpo y todas las prendas
    for mname in ["Cuerpo"] + expected_garments:
        mesh_def = meshes_by_name[mname]
        for prim in mesh_def["primitives"]:
            attrs = prim["attributes"]
            assert "WEIGHTS_0" in attrs and "JOINTS_0" in attrs, f"{path.name}/{mname}: sin pesos de skinning"
            w = read_accessor(g, b, attrs["WEIGHTS_0"])
            assert not np.isnan(w).any(), f"{path.name}/{mname}: NaN en WEIGHTS_0"
            w_sum = w.sum(axis=1)
            assert np.all(np.abs(w_sum - 1.0) < 0.02), f"{path.name}/{mname}: suma de pesos fuera de rango ({w_sum.min()}..{w_sum.max()})"

    # Validar morph targets
    body_morphs = meshes_by_name["Cuerpo"].get("extras", {}).get("targetNames", [])
    for mk in EXPECTED_BODY_MORPHS:
        assert mk in body_morphs, f"{path.name}: falta morph target {mk} en Cuerpo"

    for gm in expected_garments:
        gm_morphs = meshes_by_name[gm].get("extras", {}).get("targetNames", [])
        for sk in ("silueta_delgada", "silueta_robusta", "silueta_hombros_anchos", "silueta_cadera_suave"):
            assert sk in gm_morphs, f"{path.name}/{gm}: falta morph de silueta {sk}"

    # Validar altura y apoyo de pies en reposo (Y_min y Y_max de Cuerpo)
    pos_mins = []
    pos_maxs = []
    for prim in meshes_by_name["Cuerpo"]["primitives"]:
        pts = read_accessor(g, b, prim["attributes"]["POSITION"])
        pos_mins.append(pts.min(axis=0))
        pos_maxs.append(pts.max(axis=0))
    y_min = float(min(p[1] for p in pos_mins))
    y_max = float(max(p[1] for p in pos_maxs))
    assert -0.005 <= y_min <= 0.006, f"{path.name}: planta de pies Y_min={y_min:.4f} fuera de tolerancia"
    assert expected_height_range[0] <= y_max <= expected_height_range[1], f"{path.name}: altura Y_max={y_max:.4f} fuera de {expected_height_range}"

    # Validar animaciones
    anim_names = {a.get("name", ""): a for a in anims}
    for an in EXPECTED_ANIMS:
        assert an in anim_names, f"{path.name}: falta animacion {an}"
        anim = anim_names[an]
        assert len(anim.get("samplers", [])) > 0, f"{path.name}/{an}: sin samplers"
        max_t = max(float(read_accessor(g, b, s["input"]).max()) for s in anim["samplers"])
        assert max_t > 0.2, f"{path.name}/{an}: duracion invalida {max_t}"

    print(
        f"PASS {path.name}: huesos={len(joint_names)}, y=[{y_min:.4f}, {y_max:.4f}] m, "
        f"morphs_cuerpo={len(body_morphs)}, anims={len(anim_names)}"
    )
    return {"joint_hierarchy": joint_hierarchy, "y_min": y_min, "y_max": y_max}


def verify_props() -> None:
    obj_dir = GAME_PACK_DIR / "objetos"
    coin_path = obj_dir / "moneda_raqueros.glb"
    g, b = load_glb(coin_path)
    node_names = {n.get("name", "") for n in g.get("nodes", [])}
    assert "Grip_Hand" in node_names and "Grip_Teeth" in node_names, f"moneda_raqueros: faltan Grip_Hand/Grip_Teeth ({node_names})"
    assert len(g.get("images", [])) >= 3, f"moneda_raqueros: se esperaban >=3 texturas PBR embebidas, hay {len(g.get('images', []))}"
    coin_pts = np.concatenate([read_accessor(g, b, p["attributes"]["POSITION"]) for p in g["meshes"][0]["primitives"]], axis=0)
    dims = coin_pts.max(axis=0) - coin_pts.min(axis=0)
    assert 0.028 <= dims[0] <= 0.036 and 0.002 <= dims[1] <= 0.005, f"moneda_raqueros dims inesperadas: {dims}"
    print(f"PASS moneda_raqueros.glb: dims={dims.round(4).tolist()} m, imgs={len(g['images'])}, nodes={sorted(node_names)}")

    for fname, min_w, max_w in (
        ("papel_blanco_envuelto.glb", 0.030, 0.060),
        ("papel_blanco_suelto.glb", 0.060, 0.120),
        ("piedra_fondo.glb", 0.30, 0.55),
    ):
        gp, bp = load_glb(obj_dir / fname)
        pts = np.concatenate([read_accessor(gp, bp, p["attributes"]["POSITION"]) for p in gp["meshes"][0]["primitives"]], axis=0)
        d = pts.max(axis=0) - pts.min(axis=0)
        assert min_w <= d[0] <= max_w, f"{fname}: ancho X={d[0]:.4f} fuera de [{min_w}, {max_w}]"
        if fname == "piedra_fondo.glb":
            assert -0.005 <= float(pts[:, 1].min()) <= 0.005, f"piedra_fondo: base Y_min={pts[:,1].min():.4f}"
        print(f"PASS {fname}: dims={d.round(4).tolist()} m")


def verify_kinematics_in_blender() -> None:
    """Evalua en Blender deformacion real de pies en peso_pie_a_pie y caminar_pasos."""
    import bpy

    for kind in ("adulto", "nino"):
        blend_path = BLEND_DIR / f"{kind}_base.blend"
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        arm = bpy.data.objects["Esqueleto"]
        body = bpy.data.objects["Cuerpo"]
        deps = bpy.context.evaluated_depsgraph_get()

        # Activar animacion sobre la armature usando NLA/Action directamente
        if arm.animation_data is None:
            arm.animation_data_create()
        for t in arm.animation_data.nla_tracks:
            t.mute = True

        # Vertices de planta izquierda y derecha (en reposo Z < 0.025)
        sole_l = [v.index for v in body.data.vertices if v.co.z < 0.025 and v.co.x > 0.0]
        sole_r = [v.index for v in body.data.vertices if v.co.z < 0.025 and v.co.x < 0.0]

        for anim_name in ("peso_pie_a_pie", "caminar_pasos"):
            act = bpy.data.actions[anim_name]
            arm.animation_data.action = act
            f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])

            z_mins: List[float] = []
            plant_l_xy: List[Tuple[float, float]] = []
            plant_r_xy: List[Tuple[float, float]] = []

            for f in range(f0, f1 + 1, 3):
                bpy.context.scene.frame_set(f)
                deps.update()
                ev_body = body.evaluated_get(deps)
                me = ev_body.to_mesh()
                zs = [me.vertices[i].co.z for i in sole_l + sole_r]
                z_min = min(zs)
                z_mins.append(z_min)

                zl = min(me.vertices[i].co.z for i in sole_l)
                zr = min(me.vertices[i].co.z for i in sole_r)
                if zl < 0.008:
                    cx = sum(me.vertices[i].co.x for i in sole_l) / len(sole_l)
                    cy = sum(me.vertices[i].co.y for i in sole_l) / len(sole_l)
                    plant_l_xy.append((cx, cy))
                if zr < 0.008:
                    cx = sum(me.vertices[i].co.x for i in sole_r) / len(sole_r)
                    cy = sum(me.vertices[i].co.y for i in sole_r) / len(sole_r)
                    plant_r_xy.append((cx, cy))
                ev_body.to_mesh_clear()

            min_z = min(z_mins)
            max_z = max(z_mins)
            assert -0.008 <= min_z and max_z <= 0.012, f"{kind}/{anim_name}: contacto pies Z_min fuera de rango ({min_z:.4f}..{max_z:.4f})"

            drift_info = ""
            if anim_name == "peso_pie_a_pie":
                dl = max(math.hypot(x - plant_l_xy[0][0], y - plant_l_xy[0][1]) for x, y in plant_l_xy)
                dr = max(math.hypot(x - plant_r_xy[0][0], y - plant_r_xy[0][1]) for x, y in plant_r_xy)
                assert dl < 0.005 and dr < 0.005, f"{kind}/{anim_name}: deriva de pie L={dl:.4f} R={dr:.4f}"
                drift_info = f" deriva_max={max(dl, dr)*1000:.2f} mm"
            print(f"PASS kinematics {kind}/{anim_name}: contacto Z_min=[{min_z:.4f}, {max_z:.4f}] m{drift_info}")


def main() -> None:
    per_dir = GAME_PACK_DIR / "personajes"
    res_a = verify_character_glb(per_dir / "adulto_base.glb", (1.68, 1.78), is_child=False)
    res_c = verify_character_glb(per_dir / "nino_base.glb", (1.32, 1.42), is_child=True)
    assert res_a["joint_hierarchy"] == res_c["joint_hierarchy"], "Jerarquia de huesos distinta entre adulto y nino!"
    print("PASS paridad exacta de 60 huesos (nombre + padre) entre adulto_base y nino_base")
    verify_props()

    if "--kinematics" in sys.argv:
        verify_kinematics_in_blender()


if __name__ == "__main__":
    main()
