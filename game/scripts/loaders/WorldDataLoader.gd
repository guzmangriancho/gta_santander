class_name WorldDataLoader
extends RefCounted

## Fast binary and JSON chunk loader for the continuous 1:1 Santander + Somo world.


static func resolve_repo_path(rel_path: String) -> String:
	var res_abs := ProjectSettings.globalize_path("res://").replace("\\", "/").rstrip("/")
	var repo := res_abs.get_base_dir()
	var candidate := repo.path_join(rel_path)
	if FileAccess.file_exists(candidate) or DirAccess.dir_exists_absolute(candidate):
		return candidate
	var fallback := ProjectSettings.globalize_path("res://../" + rel_path).simplify_path()
	return fallback


static func load_json(abs_path: String) -> Variant:
	if not FileAccess.file_exists(abs_path):
		return null
	var f := FileAccess.open(abs_path, FileAccess.READ)
	if f == null:
		return null
	var text := f.get_as_text()
	f.close()
	var json := JSON.new()
	if json.parse(text) != OK:
		push_error("WorldDataLoader JSON parse error in %s: %s" % [abs_path, json.get_error_message()])
		return null
	return json.data


static func build_grid_indices(gw: int, gh: int) -> PackedInt32Array:
	var quad_cnt := (gw - 1) * (gh - 1)
	var indices := PackedInt32Array()
	indices.resize(quad_cnt * 6)
	var k := 0
	for r in range(gh - 1):
		var row_a := r * gw
		var row_b := (r + 1) * gw
		for c in range(gw - 1):
			var v00 := row_a + c
			var v10 := row_a + c + 1
			var v01 := row_b + c
			var v11 := row_b + c + 1
			# CW winding viewed from +Y
			indices[k] = v00
			indices[k + 1] = v10
			indices[k + 2] = v11
			indices[k + 3] = v00
			indices[k + 4] = v11
			indices[k + 5] = v01
			k += 6
	return indices


static func load_terrain_mesh(
	bin_path: String,
	shared_indices: PackedInt32Array,
	mat: Material = null,
) -> ArrayMesh:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return null
	var magic := f.get_buffer(4).get_string_from_ascii()
	var _ver := f.get_32()
	var gw := int(f.get_32())
	var gh := int(f.get_32())
	if magic != "GTAT" or gw < 2 or gh < 2:
		f.close()
		push_error("WorldDataLoader: invalid GTAT header in " + bin_path)
		return null
	var vc := gw * gh
	var byte_len := vc * 12
	var verts := f.get_buffer(byte_len).to_vector3_array()
	var norms := f.get_buffer(byte_len).to_vector3_array()
	f.close()

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_INDEX] = shared_indices

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if mat != null:
		mesh.surface_set_material(0, mat)
	return mesh


static func load_buildings_mesh(bin_path: String, mats: Array[Material]) -> ArrayMesh:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return null
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var num_groups := int(f.get_32())
	if magic != "GTAB" or (ver != 2 and ver != 1) or num_groups <= 0:
		f.close()
		push_error("WorldDataLoader: invalid GTAB header in " + bin_path)
		return null

	var mesh := ArrayMesh.new()
	var surf_idx := 0
	for g in range(num_groups):
		var vc := int(f.get_32())
		var ic := int(f.get_32()) if ver >= 2 else 0
		if vc <= 0 or (ver >= 2 and ic <= 0):
			continue
		var byte_len := vc * 12
		var verts := f.get_buffer(byte_len).to_vector3_array()
		var norms := f.get_buffer(byte_len).to_vector3_array()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = norms
		if ver >= 2 and ic > 0:
			arrays[Mesh.ARRAY_INDEX] = f.get_buffer(ic * 4).to_int32_array()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		if g < mats.size() and mats[g] != null:
			mesh.surface_set_material(surf_idx, mats[g])
		surf_idx += 1
	f.close()
	return mesh if surf_idx > 0 else null


static func load_roads_meshes(
	bin_path: String,
	asphalt_mat: Material,
	sidewalk_mat: Material,
	markings_mat: Material,
) -> Dictionary:
	var out := {"major": null, "minor": null, "sidewalks": null, "markings": null}
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return out
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var num_groups := int(f.get_32())
	if magic != "GTAR" or (ver != 3 and ver != 2 and ver != 1) or (num_groups != 4 and num_groups != 2):
		f.close()
		push_error("WorldDataLoader: invalid GTAR header in " + bin_path)
		return out

	var names := ["major", "minor", "sidewalks", "markings"]
	var mats := [asphalt_mat, asphalt_mat, sidewalk_mat, markings_mat]
	for g in range(num_groups):
		var vc := int(f.get_32())
		var ic := int(f.get_32()) if ver >= 3 else 0
		if vc <= 0 or (ver >= 3 and ic <= 0):
			continue
		var p_bytes := vc * 12
		var c_bytes := vc * 16
		var verts := f.get_buffer(p_bytes).to_vector3_array()
		var norms := f.get_buffer(p_bytes).to_vector3_array()
		var cols := f.get_buffer(c_bytes).to_color_array()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = norms
		arrays[Mesh.ARRAY_COLOR] = cols
		if ver >= 3 and ic > 0:
			arrays[Mesh.ARRAY_INDEX] = f.get_buffer(ic * 4).to_int32_array()
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(0, mats[g])
		out[names[g]] = mesh
	f.close()
	return out


static func load_debug_logic_mesh(bin_path: String, mat: Material) -> ArrayMesh:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return null
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var _ng := f.get_32()
	var vc := int(f.get_32())
	var ic := int(f.get_32()) if ver >= 2 else 0
	if magic != "GTAD" or vc <= 0 or (ver >= 2 and ic <= 0):
		f.close()
		return null
	var p_bytes := vc * 12
	var c_bytes := vc * 16
	var verts := f.get_buffer(p_bytes).to_vector3_array()

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	if ver <= 2:
		arrays[Mesh.ARRAY_NORMAL] = f.get_buffer(p_bytes).to_vector3_array()
	arrays[Mesh.ARRAY_COLOR] = f.get_buffer(c_bytes).to_color_array()
	if ver >= 2 and ic > 0:
		arrays[Mesh.ARRAY_INDEX] = f.get_buffer(ic * 4).to_int32_array()
	f.close()

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	return mesh


static func load_pedestrian_mesh(bin_path: String, mat: Material) -> ArrayMesh:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return null
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var _ng := f.get_32()
	var vc := int(f.get_32())
	var ic := int(f.get_32()) if ver >= 2 else 0
	if magic != "GTAP" or vc <= 0 or (ver >= 2 and ic <= 0):
		f.close()
		return null
	var p_bytes := vc * 12
	var c_bytes := vc * 16
	var verts := f.get_buffer(p_bytes).to_vector3_array()
	var norms := f.get_buffer(p_bytes).to_vector3_array()
	var cols := f.get_buffer(c_bytes).to_color_array()

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	if ver >= 2 and ic > 0:
		arrays[Mesh.ARRAY_INDEX] = f.get_buffer(ic * 4).to_int32_array()
	f.close()

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	return mesh


static func load_chunk_pois(json_path: String, chunk_center_xz: Vector2) -> Array[Dictionary]:
	var data: Variant = load_json(json_path)
	var out: Array[Dictionary] = []
	if data == null or not (data is Dictionary):
		return out
	var d := data as Dictionary
	for b in d.get("buildings", []):
		var b_top := float(b.get("base_elevation_m", 0.0)) + float(b.get("estimated_height_m", 0.0))
		for p in b.get("ground_floor_pois", []):
			var pl: Array = p["pos_local"]
			var my := maxf(float(pl[1]) + 3.0, b_top + 2.5)
			var g_local := Vector3(float(pl[0]), float(pl[1]), float(pl[2]))
			if p.has("door_pos_local") and p["door_pos_local"] is Array:
				var dp: Array = p["door_pos_local"]
				if dp.size() >= 3:
					g_local = Vector3(float(dp[0]), float(dp[1]), float(dp[2]))
			out.append({
				"name": str(p.get("name", "")),
				"category": str(p.get("category", "other")),
				"pos_local": Vector3(float(pl[0]), my, float(pl[2])),
				"pos_world": Vector3(chunk_center_xz.x + float(pl[0]), my + 2.5, chunk_center_xz.y + float(pl[2])),
				"ground_pos_world": Vector3(chunk_center_xz.x + g_local.x, g_local.y, chunk_center_xz.y + g_local.z),
			})
	for p in d.get("standalone_pois", []):
		var pl: Array = p["pos_local"]
		var my := float(pl[1]) + 3.5
		out.append({
			"name": str(p.get("name", "")),
			"category": str(p.get("category", "other")),
			"pos_local": Vector3(float(pl[0]), my, float(pl[2])),
			"pos_world": Vector3(chunk_center_xz.x + float(pl[0]), my + 2.5, chunk_center_xz.y + float(pl[2])),
			"ground_pos_world": Vector3(chunk_center_xz.x + float(pl[0]), float(pl[1]), chunk_center_xz.y + float(pl[2])),
		})
	return out


static func load_chunk_road_segments(json_path: String, chunk_center_xz: Vector2) -> Array[Dictionary]:
	var data: Variant = load_json(json_path)
	var out: Array[Dictionary] = []
	if data == null or not (data is Dictionary):
		return out
	var d := data as Dictionary
	for e in d.get("edges", []):
		var raw_pts: Array = e.get("spline_points_local", [])
		if raw_pts.size() < 2:
			continue
		var pts := PackedVector3Array()
		pts.resize(raw_pts.size())
		var min_xz := Vector2(1e12, 1e12)
		var max_xz := Vector2(-1e12, -1e12)
		for i in range(raw_pts.size()):
			var rp: Array = raw_pts[i]
			var wx := chunk_center_xz.x + float(rp[0])
			var wy := float(rp[1])
			var wz := chunk_center_xz.y + float(rp[2])
			pts[i] = Vector3(wx, wy, wz)
			min_xz.x = minf(min_xz.x, wx)
			min_xz.y = minf(min_xz.y, wz)
			max_xz.x = maxf(max_xz.x, wx)
			max_xz.y = maxf(max_xz.y, wz)
		out.append({
			"name": str(e.get("name", "")).strip_edges(),
			"ref": str(e.get("ref", "")).strip_edges(),
			"highway": str(e.get("highway", "")),
			"width_m": float(e.get("width_m", 6.0)),
			"pts": pts,
			"min_xz": min_xz,
			"max_xz": max_xz,
		})
	return out
