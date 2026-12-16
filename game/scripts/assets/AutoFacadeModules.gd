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
	st.set_normal(nrm)
	st.set_uv(Vector2(0.0, 0.0))
	st.add_vertex(a)
	st.set_normal(nrm)
	st.set_uv(Vector2(1.0, 0.0))
	st.add_vertex(b)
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
	st.set_uv(Vector2(0.0, 1.0))
	st.add_vertex(d)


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
