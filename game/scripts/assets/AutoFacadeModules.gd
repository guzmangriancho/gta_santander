class_name AutoFacadeModules
extends RefCounted

## Generador ligero de modulos arquitectonicos procedurales reutilizables para
## fachadas y bajos automaticos. Pivote en centro inferior sobre el plano del muro (+Z).

static var _mat_cache: Dictionary = {}


static func _get_mat(key: String, color: Color, roughness: float, metallic: float = 0.0) -> StandardMaterial3D:
	if _mat_cache.has(key):
		return _mat_cache[key] as StandardMaterial3D
	var mat := StandardMaterial3D.new()
	mat.resource_name = key
	mat.albedo_color = color
	mat.roughness = roughness
	mat.metallic = metallic
	_mat_cache[key] = mat
	return mat


static func _append_box(st: SurfaceTool, center: Vector3, size: Vector3) -> void:
	var hx := size.x * 0.5
	var hy := size.y * 0.5
	var hz := size.z * 0.5
	var p000 := center + Vector3(-hx, -hy, -hz)
	var p100 := center + Vector3(hx, -hy, -hz)
	var p110 := center + Vector3(hx, hy, -hz)
	var p010 := center + Vector3(-hx, hy, -hz)
	var p001 := center + Vector3(-hx, -hy, hz)
	var p101 := center + Vector3(hx, -hy, hz)
	var p111 := center + Vector3(hx, hy, hz)
	var p011 := center + Vector3(-hx, hy, hz)

	# +Z front
	_emit_quad(st, p001, p101, p111, p011, Vector3(0, 0, 1))
	# -Z back
	_emit_quad(st, p100, p000, p010, p110, Vector3(0, 0, -1))
	# +X right
	_emit_quad(st, p101, p100, p110, p111, Vector3(1, 0, 0))
	# -X left
	_emit_quad(st, p000, p001, p011, p010, Vector3(-1, 0, 0))
	# +Y top
	_emit_quad(st, p011, p111, p110, p010, Vector3(0, 1, 0))
	# -Y bottom
	_emit_quad(st, p000, p100, p101, p001, Vector3(0, -1, 0))


static func _emit_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, nrm: Vector3) -> void:
	# En Godot el frente visible con cull_back usa orden horario (CW) visto desde +nrm.
	st.set_normal(nrm)
	st.set_uv(Vector2(0.0, 0.0))
	st.add_vertex(a)
	st.set_normal(nrm)
	st.set_uv(Vector2(0.0, 1.0))
	st.add_vertex(d)
	st.set_normal(nrm)
	st.set_uv(Vector2(1.0, 1.0))
	st.add_vertex(c)

	st.set_normal(nrm)
	st.set_uv(Vector2(0.0, 0.0))
	st.add_vertex(a)
	st.set_normal(nrm)
	st.set_uv(Vector2(1.0, 1.0))
	st.add_vertex(c)
	st.set_normal(nrm)
	st.set_uv(Vector2(1.0, 0.0))
	st.add_vertex(b)


static func _build_multi_surface_mesh(parts: Array[Dictionary]) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for part in parts:
		var boxes: Array = part["boxes"] as Array
		if boxes.is_empty():
			continue
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for b_v in boxes:
			var b: Array = b_v as Array
			_append_box(st, b[0] as Vector3, b[1] as Vector3)
		st.commit(mesh)
		var mat: Material = part["mat"] as Material
		if mat != null and mesh.get_surface_count() > 0:
			mesh.surface_set_material(mesh.get_surface_count() - 1, mat)
	return mesh


static func build_galeria_santander() -> ArrayMesh:
	var stone := _get_mat("mod_stone_trim", Color(0.84, 0.80, 0.74), 0.88)
	var frame := _get_mat("mod_galeria_frame", Color(0.92, 0.90, 0.86), 0.62)
	var apron := _get_mat("mod_galeria_apron", Color(0.79, 0.77, 0.73), 0.75)
	var glass := _get_mat("mod_glass_dark", Color(0.11, 0.17, 0.23), 0.18, 0.14)
	return _build_multi_surface_mesh([
		{
			"mat": stone,
			"boxes": [
				[Vector3(0.0, -0.01, 0.22), Vector3(1.54, 0.10, 0.44)],
				[Vector3(0.0, 2.44, 0.23), Vector3(1.56, 0.10, 0.46)],
			],
		},
		{
			"mat": apron,
			"boxes": [
				[Vector3(0.0, 0.36, 0.19), Vector3(1.44, 0.64, 0.38)],
			],
		},
		{
			"mat": glass,
			"boxes": [
				[Vector3(0.0, 1.535, 0.18), Vector3(1.36, 1.71, 0.34)],
			],
		},
		{
			"mat": frame,
			"boxes": [
				[Vector3(-0.69, 1.535, 0.20), Vector3(0.08, 1.71, 0.40)],
				[Vector3(0.69, 1.535, 0.20), Vector3(0.08, 1.71, 0.40)],
				[Vector3(0.0, 1.535, 0.37), Vector3(0.06, 1.71, 0.06)],
				[Vector3(0.0, 1.58, 0.37), Vector3(1.36, 0.06, 0.06)],
				[Vector3(0.0, 0.71, 0.37), Vector3(1.44, 0.06, 0.06)],
			],
		},
	])


static func build_cornisa_imposta_2m() -> ArrayMesh:
	var stone := _get_mat("mod_stone_trim", Color(0.84, 0.80, 0.74), 0.88)
	return _build_multi_surface_mesh([
		{
			"mat": stone,
			"boxes": [
				[Vector3(0.0, 0.045, 0.05), Vector3(2.0, 0.09, 0.10)],
				[Vector3(0.0, 0.125, 0.07), Vector3(2.0, 0.07, 0.14)],
			],
		},
	])


static func build_bajo_mod_portal_marco() -> ArrayMesh:
	var stone := _get_mat("mod_stone_trim", Color(0.82, 0.78, 0.72), 0.86)
	var step_mat := _get_mat("mod_granite_plinth", Color(0.54, 0.53, 0.51), 0.88)
	var glass := _get_mat("mod_glass_dark", Color(0.11, 0.17, 0.23), 0.18, 0.14)
	return _build_multi_surface_mesh([
		{
			"mat": step_mat,
			"boxes": [
				[Vector3(0.0, 0.04, 0.07), Vector3(1.74, 0.08, 0.14)],
			],
		},
		{
			"mat": stone,
			"boxes": [
				[Vector3(-0.78, 1.275, 0.07), Vector3(0.18, 2.55, 0.14)],
				[Vector3(0.78, 1.275, 0.07), Vector3(0.18, 2.55, 0.14)],
				[Vector3(0.0, 2.44, 0.07), Vector3(1.74, 0.22, 0.14)],
			],
		},
		{
			"mat": glass,
			"boxes": [
				[Vector3(0.0, 2.24, 0.03), Vector3(1.38, 0.20, 0.06)],
			],
		},
	])


static func build_bajo_mod_escaparate_tienda() -> ArrayMesh:
	var plinth := _get_mat("mod_granite_plinth", Color(0.54, 0.53, 0.51), 0.88)
	var shop_frame := _get_mat("mod_shop_frame", Color(0.24, 0.27, 0.30), 0.52, 0.25)
	var frieze := _get_mat("mod_shop_frieze", Color(0.86, 0.84, 0.79), 0.78)
	var glass := _get_mat("mod_glass_shop", Color(0.10, 0.16, 0.22), 0.14, 0.22)
	return _build_multi_surface_mesh([
		{
			"mat": plinth,
			"boxes": [
				[Vector3(0.0, 0.19, 0.06), Vector3(2.20, 0.38, 0.12)],
			],
		},
		{
			"mat": frieze,
			"boxes": [
				[Vector3(0.0, 2.47, 0.08), Vector3(2.20, 0.36, 0.16)],
			],
		},
		{
			"mat": shop_frame,
			"boxes": [
				[Vector3(-1.02, 1.325, 0.07), Vector3(0.16, 2.65, 0.14)],
				[Vector3(1.02, 1.325, 0.07), Vector3(0.16, 2.65, 0.14)],
				[Vector3(0.0, 1.32, 0.05), Vector3(0.06, 1.88, 0.06)],
			],
		},
		{
			"mat": glass,
			"boxes": [
				[Vector3(0.0, 1.32, 0.03), Vector3(1.88, 1.88, 0.05)],
			],
		},
	])


static func build_bajo_mod_bar() -> ArrayMesh:
	var timber := _get_mat("mod_bar_timber", Color(0.32, 0.21, 0.14), 0.68)
	var plinth := _get_mat("mod_granite_plinth", Color(0.54, 0.53, 0.51), 0.88)
	var brass := _get_mat("mod_bar_trim", Color(0.68, 0.56, 0.34), 0.38, 0.45)
	var warm_glass := _get_mat("mod_glass_warm", Color(0.24, 0.21, 0.16), 0.16, 0.15)
	return _build_multi_surface_mesh([
		{
			"mat": plinth,
			"boxes": [
				[Vector3(0.0, 0.23, 0.065), Vector3(2.20, 0.46, 0.13)],
			],
		},
		{
			"mat": timber,
			"boxes": [
				[Vector3(-1.01, 1.325, 0.075), Vector3(0.18, 2.65, 0.15)],
				[Vector3(1.01, 1.325, 0.075), Vector3(0.18, 2.65, 0.15)],
				[Vector3(0.0, 2.46, 0.09), Vector3(2.20, 0.38, 0.18)],
				[Vector3(0.0, 1.36, 0.055), Vector3(0.06, 1.78, 0.06)],
			],
		},
		{
			"mat": brass,
			"boxes": [
				[Vector3(0.0, 0.50, 0.085), Vector3(1.88, 0.08, 0.13)],
			],
		},
		{
			"mat": warm_glass,
			"boxes": [
				[Vector3(0.0, 1.36, 0.03), Vector3(1.84, 1.78, 0.05)],
			],
		},
	])


static func build_bajo_mod_persiana() -> ArrayMesh:
	var stone := _get_mat("mod_stone_trim", Color(0.82, 0.78, 0.72), 0.86)
	var shutter := _get_mat("mod_shutter_metal", Color(0.42, 0.44, 0.46), 0.56, 0.35)
	var shutter_rib := _get_mat("mod_shutter_rib", Color(0.32, 0.34, 0.36), 0.62, 0.30)
	return _build_multi_surface_mesh([
		{
			"mat": stone,
			"boxes": [
				[Vector3(-1.00, 1.26, 0.06), Vector3(0.16, 2.52, 0.12)],
				[Vector3(1.00, 1.26, 0.06), Vector3(0.16, 2.52, 0.12)],
				[Vector3(0.0, 2.38, 0.07), Vector3(2.16, 0.28, 0.14)],
			],
		},
		{
			"mat": shutter,
			"boxes": [
				[Vector3(0.0, 1.14, 0.035), Vector3(1.84, 2.16, 0.06)],
			],
		},
		{
			"mat": shutter_rib,
			"boxes": [
				[Vector3(0.0, 0.09, 0.05), Vector3(1.84, 0.08, 0.08)],
				[Vector3(0.0, 0.84, 0.05), Vector3(1.84, 0.05, 0.07)],
				[Vector3(0.0, 1.56, 0.05), Vector3(1.84, 0.05, 0.07)],
			],
		},
	])


static func build_bajo_mod_ciego() -> ArrayMesh:
	var stone := _get_mat("mod_stone_trim", Color(0.82, 0.78, 0.72), 0.86)
	var plinth := _get_mat("mod_granite_plinth", Color(0.54, 0.53, 0.51), 0.88)
	var infill := _get_mat("mod_ciego_infill", Color(0.75, 0.72, 0.67), 0.90)
	var vent := _get_mat("mod_shutter_rib", Color(0.32, 0.34, 0.36), 0.62, 0.30)
	return _build_multi_surface_mesh([
		{
			"mat": plinth,
			"boxes": [
				[Vector3(0.0, 0.175, 0.05), Vector3(2.06, 0.35, 0.10)],
			],
		},
		{
			"mat": stone,
			"boxes": [
				[Vector3(-0.94, 1.21, 0.045), Vector3(0.18, 2.42, 0.09)],
				[Vector3(0.94, 1.21, 0.045), Vector3(0.18, 2.42, 0.09)],
				[Vector3(0.0, 2.31, 0.05), Vector3(2.06, 0.22, 0.10)],
			],
		},
		{
			"mat": infill,
			"boxes": [
				[Vector3(0.0, 1.275, 0.025), Vector3(1.70, 1.85, 0.04)],
			],
		},
		{
			"mat": vent,
			"boxes": [
				[Vector3(0.0, 1.92, 0.04), Vector3(0.62, 0.24, 0.05)],
			],
		},
	])


static func _build_bajo_toldo(key: String, fabric_color: Color) -> ArrayMesh:
	var frame := _get_mat("mod_shop_frame", Color(0.24, 0.27, 0.30), 0.52, 0.25)
	var fabric := _get_mat(key, fabric_color, 0.85)
	return _build_multi_surface_mesh([
		{
			"mat": frame,
			"boxes": [
				[Vector3(0.0, -0.04, 0.04), Vector3(2.16, 0.08, 0.08)],
			],
		},
		{
			"mat": fabric,
			"boxes": [
				[Vector3(0.0, -0.10, 0.22), Vector3(2.12, 0.10, 0.36)],
				[Vector3(0.0, -0.22, 0.44), Vector3(2.12, 0.14, 0.28)],
				[Vector3(0.0, -0.30, 0.56), Vector3(2.12, 0.08, 0.04)],
			],
		},
	])


static func build_bajo_mod_toldo_verde() -> ArrayMesh:
	return _build_bajo_toldo("mod_toldo_verde", Color(0.16, 0.30, 0.22))


static func build_bajo_mod_toldo_burdeos() -> ArrayMesh:
	return _build_bajo_toldo("mod_toldo_burdeos", Color(0.42, 0.16, 0.18))


static func register_into_catalog(
	mesh_cache: Dictionary,
	aabb_cache: Dictionary,
	piece_meta: Dictionary,
	model_paths: Dictionary
) -> void:
	var defs: Array[Dictionary] = [
		{
			"id": "galeria_santander",
			"family": "galeria",
			"mesh": build_galeria_santander(),
			"min": Vector3(-0.78, -0.06, 0.0),
			"max": Vector3(0.78, 2.49, 0.46),
		},
		{
			"id": "cornisa_imposta_2m",
			"family": "moldura",
			"mesh": build_cornisa_imposta_2m(),
			"min": Vector3(-1.0, 0.0, 0.0),
			"max": Vector3(1.0, 0.16, 0.14),
		},
		{
			"id": "bajo_mod_portal_marco",
			"family": "bajo",
			"mesh": build_bajo_mod_portal_marco(),
			"min": Vector3(-0.87, 0.0, 0.0),
			"max": Vector3(0.87, 2.55, 0.14),
		},
		{
			"id": "bajo_mod_escaparate_tienda",
			"family": "bajo",
			"mesh": build_bajo_mod_escaparate_tienda(),
			"min": Vector3(-1.10, 0.0, 0.0),
			"max": Vector3(1.10, 2.65, 0.16),
		},
		{
			"id": "bajo_mod_bar",
			"family": "bajo",
			"mesh": build_bajo_mod_bar(),
			"min": Vector3(-1.10, 0.0, 0.0),
			"max": Vector3(1.10, 2.65, 0.18),
		},
		{
			"id": "bajo_mod_persiana",
			"family": "bajo",
			"mesh": build_bajo_mod_persiana(),
			"min": Vector3(-1.08, 0.0, 0.0),
			"max": Vector3(1.08, 2.52, 0.14),
		},
		{
			"id": "bajo_mod_ciego",
			"family": "bajo",
			"mesh": build_bajo_mod_ciego(),
			"min": Vector3(-1.03, 0.0, 0.0),
			"max": Vector3(1.03, 2.42, 0.10),
		},
		{
			"id": "bajo_mod_toldo_verde",
			"family": "bajo_toldo",
			"mesh": build_bajo_mod_toldo_verde(),
			"min": Vector3(-1.08, -0.34, 0.0),
			"max": Vector3(1.08, 0.0, 0.58),
		},
		{
			"id": "bajo_mod_toldo_burdeos",
			"family": "bajo_toldo",
			"mesh": build_bajo_mod_toldo_burdeos(),
			"min": Vector3(-1.08, -0.34, 0.0),
			"max": Vector3(1.08, 0.0, 0.58),
		},
	]
	for d in defs:
		var mid: String = str(d["id"])
		var m: ArrayMesh = d["mesh"] as ArrayMesh
		var v_min: Vector3 = d["min"] as Vector3
		var v_max: Vector3 = d["max"] as Vector3
		mesh_cache[mid] = m
		aabb_cache[mid] = m.get_aabb()
		piece_meta[mid] = {
			"min": v_min,
			"max": v_max,
			"size": v_max - v_min,
			"anchor": "fachada",
			"family": str(d["family"]),
		}
		model_paths[mid] = "procedural://" + mid
