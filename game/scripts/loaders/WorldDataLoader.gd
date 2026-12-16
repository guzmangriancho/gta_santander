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
	use_grid_uv: bool = false,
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
	if use_grid_uv:
		var uv := PackedVector2Array()
		uv.resize(vc)
		for z in range(gh):
			for x in range(gw):
				uv[z * gw + x] = Vector2(float(x) / float(gw - 1), float(z) / float(gh - 1))
		arrays[Mesh.ARRAY_TEX_UV] = uv

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if mat != null:
		mesh.surface_set_material(0, mat)
	return mesh


static func _read_terrain_raw(bin_path: String) -> Dictionary:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return {}
	var magic := f.get_buffer(4).get_string_from_ascii()
	var _ver := f.get_32()
	var gw := int(f.get_32())
	var gh := int(f.get_32())
	if magic != "GTAT" or gw < 2 or gh < 2:
		f.close()
		push_error("WorldDataLoader: invalid GTAT header in " + bin_path)
		return {}
	var vc := gw * gh
	var byte_len := vc * 12
	var verts := f.get_buffer(byte_len).to_vector3_array()
	var norms := f.get_buffer(byte_len).to_vector3_array()
	f.close()

	# Optional conforming mesh for authored cuts. Keep the regular grid for
	# surface-height queries and never bring back its faces at another LOD.
	var contour := _read_terrain_contour(bin_path.get_base_dir().path_join("terrain_contour.bin"))

	var mid_verts := PackedVector3Array()
	var mid_norms := PackedVector3Array()
	if gw == 101 and gh == 101:
		mid_verts.resize(51 * 51)
		mid_norms.resize(51 * 51)
		var dst := 0
		for gr in range(51):
			var row_off := (gr * 2) * 101
			for gc in range(51):
				var src_i := row_off + (gc * 2)
				mid_verts[dst] = verts[src_i]
				mid_norms[dst] = norms[src_i]
				dst += 1

	var heights := PackedFloat32Array()
	heights.resize(verts.size())
	for i in range(verts.size()):
		heights[i] = verts[i].y

	return {
		"gw": gw,
		"gh": gh,
		"verts": verts,
		"norms": norms,
		"mid_verts": mid_verts,
		"mid_norms": mid_norms,
		"heights": heights,
		"contour": contour,
	}


static func _read_terrain_contour(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var magic := f.get_buffer(4).get_string_from_ascii()
	var version := f.get_32()
	var vc := f.get_32()
	var ic := f.get_32()
	if magic != "GTCT" or version != 1 or vc < 3 or ic < 3 or ic % 3 != 0 or f.get_length() != 16 + 24 * vc + 4 * ic:
		push_error("WorldDataLoader: invalid terrain contour " + path)
		return {}
	var verts := f.get_buffer(vc * 12).to_vector3_array()
	var norms := f.get_buffer(vc * 12).to_vector3_array()
	var indices := f.get_buffer(ic * 4).to_int32_array()
	return {"verts": verts, "norms": norms, "indices": indices}


static func build_terrain_pair_from_raw(
	raw: Dictionary,
	shared_indices_near: PackedInt32Array,
	shared_indices_mid: PackedInt32Array,
	mat: Material = null,
) -> Dictionary:
	if raw.is_empty():
		return {"near": null, "mid": null, "heights": PackedFloat32Array()}
	var verts: PackedVector3Array = raw.get("verts", PackedVector3Array()) as PackedVector3Array
	var norms: PackedVector3Array = raw.get("norms", PackedVector3Array()) as PackedVector3Array
	var contour: Dictionary = raw.get("contour", {})
	var near_indices := shared_indices_near
	if not contour.is_empty():
		verts = contour["verts"]
		norms = contour["norms"]
		near_indices = contour["indices"]
	var near_arrays := []
	near_arrays.resize(Mesh.ARRAY_MAX)
	near_arrays[Mesh.ARRAY_VERTEX] = verts
	near_arrays[Mesh.ARRAY_NORMAL] = norms
	near_arrays[Mesh.ARRAY_INDEX] = near_indices
	var near_mesh := ArrayMesh.new()
	near_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, near_arrays)
	if mat != null:
		near_mesh.surface_set_material(0, mat)

	var mid_mesh: ArrayMesh = null
	var mid_verts: PackedVector3Array = raw.get("mid_verts", PackedVector3Array()) as PackedVector3Array
	var mid_norms: PackedVector3Array = raw.get("mid_norms", PackedVector3Array()) as PackedVector3Array
	if contour.is_empty() and mid_verts.size() == 51 * 51 and shared_indices_mid.size() == 50 * 50 * 6:
		var mid_arrays := []
		mid_arrays.resize(Mesh.ARRAY_MAX)
		mid_arrays[Mesh.ARRAY_VERTEX] = mid_verts
		mid_arrays[Mesh.ARRAY_NORMAL] = mid_norms
		mid_arrays[Mesh.ARRAY_INDEX] = shared_indices_mid
		mid_mesh = ArrayMesh.new()
		mid_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mid_arrays)
		if mat != null:
			mid_mesh.surface_set_material(0, mat)

	return {
		"near": near_mesh,
		"mid": mid_mesh,
		"heights": raw.get("heights", PackedFloat32Array()) as PackedFloat32Array,
	}


static func load_terrain_mesh_lod_pair(
	bin_path: String,
	shared_indices_near: PackedInt32Array,
	shared_indices_mid: PackedInt32Array,
	mat: Material = null,
) -> Dictionary:
	var raw := _read_terrain_raw(bin_path)
	return build_terrain_pair_from_raw(raw, shared_indices_near, shared_indices_mid, mat)


static func _read_buildings_raw(bin_path: String) -> Dictionary:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return {}
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var num_groups := int(f.get_32())
	if magic != "GTAB" or (ver != 2 and ver != 1) or num_groups <= 0:
		f.close()
		push_error("WorldDataLoader: invalid GTAB header in " + bin_path)
		return {}

	var groups: Array[Dictionary] = []
	for g in range(num_groups):
		var vc := int(f.get_32())
		var ic := int(f.get_32()) if ver >= 2 else 0
		if vc <= 0:
			continue
		var byte_len := vc * 12
		var verts := f.get_buffer(byte_len).to_vector3_array()
		var norms := f.get_buffer(byte_len).to_vector3_array()
		var idx := PackedInt32Array()
		if ver >= 2 and ic > 0:
			idx = f.get_buffer(ic * 4).to_int32_array()
		if ver >= 2 and ic <= 0:
			continue
		groups.append({
			"g": g,
			"verts": verts,
			"norms": norms,
			"indices": idx,
		})
	f.close()
	return {"num_groups": num_groups, "groups": groups}


static func build_buildings_mesh_from_raw(raw: Dictionary, mats: Array[Material]) -> ArrayMesh:
	if raw.is_empty():
		return null
	var num_groups := int(raw.get("num_groups", 0))
	var groups_v: Variant = raw.get("groups", [])
	if not (groups_v is Array):
		return null
	var mesh := ArrayMesh.new()
	var surf_idx := 0
	for gv in (groups_v as Array):
		var gd: Dictionary = gv as Dictionary
		var g := int(gd["g"])
		var verts: PackedVector3Array = gd["verts"] as PackedVector3Array
		var norms: PackedVector3Array = gd["norms"] as PackedVector3Array
		var idx: PackedInt32Array = gd["indices"] as PackedInt32Array
		if verts.is_empty():
			continue
		var mat_idx := g
		if num_groups <= 4 and g == num_groups - 1:
			mat_idx = 9 # legacy foundation group; never classify it as roof
		if num_groups <= 4 and mat_idx != 9 and mats.size() >= 12 and not idx.is_empty():
			# Today's landmark cutouts live in these legacy binaries. Keep every
			# triangle and split only the index stream by its existing normals.
			var roof_indices := PackedInt32Array()
			var wall_indices := PackedInt32Array()
			for j in range(0, idx.size(), 3):
				var a := idx[j]
				var b := idx[j + 1]
				var c := idx[j + 2]
				if norms[a].y > 0.72 and norms[b].y > 0.72 and norms[c].y > 0.72:
					roof_indices.append(a)
					roof_indices.append(b)
					roof_indices.append(c)
				else:
					wall_indices.append(a)
					wall_indices.append(b)
					wall_indices.append(c)
			if not roof_indices.is_empty():
				_append_building_surface(mesh, verts, norms, roof_indices, mats[10 if g == 0 else 11])
				surf_idx += 1
			if wall_indices.is_empty():
				continue
			idx = wall_indices
		var mat: Material = mats[mat_idx] if mat_idx < mats.size() else null
		_append_building_surface(mesh, verts, norms, idx, mat)
		surf_idx += 1
	return mesh if surf_idx > 0 else null


static func _append_building_surface(mesh: ArrayMesh, verts: PackedVector3Array, norms: PackedVector3Array, idx: PackedInt32Array, mat: Material) -> void:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	if not idx.is_empty():
		arrays[Mesh.ARRAY_INDEX] = idx
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if mat != null:
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat)


static func load_buildings_mesh(bin_path: String, mats: Array[Material]) -> ArrayMesh:
	return build_buildings_mesh_from_raw(_read_buildings_raw(bin_path), mats)


static func _read_roads_raw(bin_path: String) -> Dictionary:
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
		var idx := PackedInt32Array()
		if ver >= 3 and ic > 0:
			idx = f.get_buffer(ic * 4).to_int32_array()
		out[names[g]] = {
			"verts": verts,
			"norms": norms,
			"cols": cols,
			"indices": idx,
		}
	f.close()
	return out


static func build_roads_meshes_from_raw(
	raw: Dictionary,
	asphalt_mat: Material,
	sidewalk_mat: Material,
	markings_mat: Material,
) -> Dictionary:
	var out := {"major": null, "minor": null, "sidewalks": null, "markings": null}
	if raw.is_empty():
		return out
	var names := ["major", "minor", "sidewalks", "markings"]
	var mats := [asphalt_mat, asphalt_mat, sidewalk_mat, markings_mat]
	for g in range(4):
		var k: String = names[g]
		var gd_v: Variant = raw.get(k)
		if not (gd_v is Dictionary):
			continue
		var gd: Dictionary = gd_v as Dictionary
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = gd["verts"]
		arrays[Mesh.ARRAY_NORMAL] = gd["norms"]
		arrays[Mesh.ARRAY_COLOR] = gd["cols"]
		var idx: PackedInt32Array = gd["indices"] as PackedInt32Array
		if not idx.is_empty():
			arrays[Mesh.ARRAY_INDEX] = idx
		var mesh := ArrayMesh.new()
		# GTAR v3 uses explicit, uniform bake colors for finished deck classes.
		# Leave dirt, junction details, curbs and markings with their original tint.
		var mat := mats[g] as StandardMaterial3D
		if g < 3 and not idx.is_empty() and mat != null and mat.albedo_texture != null:
			var split: Array = gd.get("deck_indices", [])
			if split.is_empty():
				split = _split_road_deck_indices(gd["cols"], idx, g)
			var keep: PackedInt32Array = split[0]
			var finish: PackedInt32Array = split[1]
			if not keep.is_empty():
				arrays[Mesh.ARRAY_INDEX] = keep
				mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
				var flat := StandardMaterial3D.new()
				flat.vertex_color_use_as_albedo = true
				flat.roughness = mat.roughness
				mesh.surface_set_material(0, flat)
			if not finish.is_empty():
				arrays[Mesh.ARRAY_INDEX] = finish
				mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
				mesh.surface_set_material(mesh.get_surface_count() - 1, mat)
		else:
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
			if g < 3 and mat != null and mat.albedo_texture != null:
				var legacy := StandardMaterial3D.new()
				legacy.vertex_color_use_as_albedo = true
				legacy.roughness = mat.roughness
				mesh.surface_set_material(0, legacy)
			else:
				mesh.surface_set_material(0, mats[g])
		out[k] = mesh
	return out


# Pure buffer work: classify each vertex once, then keep triangle and
# surface ordering identical to the synchronous loader. No Resources or
# rendering/physics calls occur in the worker.
static func _split_road_deck_indices(colors: PackedColorArray, indices: PackedInt32Array, group: int) -> Array:
	var finished := PackedByteArray()
	finished.resize(colors.size())
	for i in colors.size():
		finished[i] = int(_is_finished_road_deck(colors[i], group))
	var keep := PackedInt32Array()
	var finish := PackedInt32Array()
	for i in range(0, indices.size(), 3):
		var a := indices[i]
		var b := indices[i + 1]
		var c := indices[i + 2]
		if finished[a] and finished[b] and finished[c]:
			finish.append(a)
			finish.append(b)
			finish.append(c)
		else:
			keep.append(a)
			keep.append(b)
			keep.append(c)
	return [keep, finish]


static func _is_finished_road_deck(color: Color, group: int) -> bool:
	if group == 2:
		return _same_bake_color(color, Color(0.73, 0.71, 0.67))
	# The structuring colors in GTAR identify paved tops, not different asphalt.
	# Procedural tunnels use roads._asphalt_rgba; authored single/twin bores
	# use their own deck palettes. Share the native surface-road material for
	# all three, without touching skirts, raised paths, dirt or paint.
	return (
		_same_bake_color(color, Color(0.20, 0.21, 0.24))
		or _same_bake_color(color, Color(0.26, 0.27, 0.30))
		or _same_bake_color(color, Color(0.28, 0.24, 0.34))
		or _same_bake_color(color, Color(0.225, 0.23, 0.245))
		or _same_bake_color(color, Color(0.24, 0.245, 0.255))
	)


static func _same_bake_color(a: Color, b: Color) -> bool:
	return absf(a.r - b.r) < 0.005 and absf(a.g - b.g) < 0.005 and absf(a.b - b.b) < 0.005


static func load_roads_meshes(
	bin_path: String,
	asphalt_mat: Material,
	sidewalk_mat: Material,
	markings_mat: Material,
) -> Dictionary:
	return build_roads_meshes_from_raw(_read_roads_raw(bin_path), asphalt_mat, sidewalk_mat, markings_mat)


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


static func _read_pedestrian_raw(bin_path: String) -> Dictionary:
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return {}
	var magic := f.get_buffer(4).get_string_from_ascii()
	var ver := int(f.get_32())
	var _ng := f.get_32()
	var vc := int(f.get_32())
	var ic := int(f.get_32()) if ver >= 2 else 0
	if magic != "GTAP" or vc <= 0 or (ver >= 2 and ic <= 0):
		f.close()
		return {}
	var p_bytes := vc * 12
	var c_bytes := vc * 16
	var verts := f.get_buffer(p_bytes).to_vector3_array()
	var norms := f.get_buffer(p_bytes).to_vector3_array()
	var cols := f.get_buffer(c_bytes).to_color_array()
	var idx := PackedInt32Array()
	if ver >= 2 and ic > 0:
		idx = f.get_buffer(ic * 4).to_int32_array()
	f.close()
	return {
		"verts": verts,
		"norms": norms,
		"cols": cols,
		"indices": idx,
	}


static func build_pedestrian_mesh_from_raw(raw: Dictionary, mat: Material) -> ArrayMesh:
	if raw.is_empty():
		return null
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = raw["verts"]
	arrays[Mesh.ARRAY_NORMAL] = raw["norms"]
	arrays[Mesh.ARRAY_COLOR] = raw["cols"]
	var idx: PackedInt32Array = raw["indices"] as PackedInt32Array
	if not idx.is_empty():
		arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	return mesh


static func load_pedestrian_mesh(bin_path: String, mat: Material) -> ArrayMesh:
	return build_pedestrian_mesh_from_raw(_read_pedestrian_raw(bin_path), mat)


static func read_chunk_raw_async_payload(meta: Dictionary, world_dir: String) -> Dictionary:
	var cdir := world_dir.path_join(str(meta["dir"]))
	var out: Dictionary = {
		"terrain": {},
		"buildings": {},
		"roads": {},
		"pedestrian": {},
	}
	if bool(meta.get("has_terrain_mesh", false)):
		out["terrain"] = _read_terrain_raw(cdir.path_join("terrain_mesh.bin"))
	if bool(meta.get("has_buildings_mesh", false)):
		out["buildings"] = _read_buildings_raw(cdir.path_join("buildings_mesh.bin"))
	if bool(meta.get("has_roads_mesh", false)):
		var roads := _read_roads_raw(cdir.path_join("roads_mesh.bin"))
		var names := ["major", "minor", "sidewalks"]
		for g in names.size():
			var data: Variant = roads.get(names[g])
			if data is Dictionary and not (data["indices"] as PackedInt32Array).is_empty():
				data["deck_indices"] = _split_road_deck_indices(data["cols"], data["indices"], g)
		out["roads"] = roads
	if bool(meta.get("has_pedestrian_mesh", false)):
		out["pedestrian"] = _read_pedestrian_raw(cdir.path_join("pedestrian_mesh.bin"))
	return out


static func load_chunk_pois(json_path: String, chunk_center_xz: Vector2) -> Array[Dictionary]:
	var data: Variant = load_json(json_path)
	if data == null or not (data is Dictionary):
		return []
	return extract_pois_from_dict(data as Dictionary, chunk_center_xz)


static func extract_pois_from_dict(d: Dictionary, chunk_center_xz: Vector2) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for bv in d.get("buildings", []):
		if not (bv is Dictionary):
			continue
		var b: Dictionary = bv as Dictionary
		var b_top := float(b.get("base_elevation_m", 0.0)) + float(b.get("estimated_height_m", 0.0))
		for pv in b.get("ground_floor_pois", []):
			if not (pv is Dictionary):
				continue
			var p: Dictionary = pv as Dictionary
			var pl: Array = p["pos_local"] as Array
			var my := maxf(float(pl[1]) + 3.0, b_top + 2.5)
			var g_local := Vector3(float(pl[0]), float(pl[1]), float(pl[2]))
			if p.has("door_pos_local") and p["door_pos_local"] is Array:
				var dp: Array = p["door_pos_local"] as Array
				if dp.size() >= 3:
					g_local = Vector3(float(dp[0]), float(dp[1]), float(dp[2]))
			out.append({
				"name": str(p.get("name", "")),
				"category": str(p.get("category", "other")),
				"pos_local": Vector3(float(pl[0]), my, float(pl[2])),
				"pos_world": Vector3(chunk_center_xz.x + float(pl[0]), my + 2.5, chunk_center_xz.y + float(pl[2])),
				"ground_pos_world": Vector3(chunk_center_xz.x + g_local.x, g_local.y, chunk_center_xz.y + g_local.z),
			})
	for pv2 in d.get("standalone_pois", []):
		if not (pv2 is Dictionary):
			continue
		var p2: Dictionary = pv2 as Dictionary
		var pl2: Array = p2["pos_local"] as Array
		var my2 := float(pl2[1]) + 3.5
		out.append({
			"name": str(p2.get("name", "")),
			"category": str(p2.get("category", "other")),
			"pos_local": Vector3(float(pl2[0]), my2, float(pl2[2])),
			"pos_world": Vector3(chunk_center_xz.x + float(pl2[0]), my2 + 2.5, chunk_center_xz.y + float(pl2[2])),
			"ground_pos_world": Vector3(chunk_center_xz.x + float(pl2[0]), float(pl2[1]), chunk_center_xz.y + float(pl2[2])),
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


static func load_terrain_heights(bin_path: String) -> PackedFloat32Array:
	var hm_path := bin_path.get_base_dir().path_join("terrain_heightmap.bin")
	if FileAccess.file_exists(hm_path):
		var hf := FileAccess.open(hm_path, FileAccess.READ)
		if hf != null:
			var expected_bytes := 101 * 101 * 4
			if hf.get_length() == expected_bytes:
				var fast_h := hf.get_buffer(expected_bytes).to_float32_array()
				hf.close()
				return fast_h
			hf.close()

	var heights := PackedFloat32Array()
	var f := FileAccess.open(bin_path, FileAccess.READ)
	if f == null:
		return heights
	var magic := f.get_buffer(4).get_string_from_ascii()
	var _ver := f.get_32()
	var gw := int(f.get_32())
	var gh := int(f.get_32())
	if magic != "GTAT" or gw < 2 or gh < 2:
		f.close()
		return heights
	var vc := gw * gh
	var verts := f.get_buffer(vc * 12).to_vector3_array()
	f.close()
	heights.resize(verts.size())
	for i in range(verts.size()):
		heights[i] = verts[i].y
	return heights


static func load_chunk_pedestrian_surfaces(
	json_path: String,
	_chunk_id: String,
	chunk_center_xz: Vector2
) -> Dictionary:
	var areas_list: Array[Dictionary] = []
	var areas_by_id: Dictionary = {}
	var walkways_list: Array[Dictionary] = []
	var walkways_by_id: Dictionary = {}

	var data: Variant = load_json(json_path)
	if not (data is Dictionary):
		return {
			"areas": areas_list,
			"areas_by_id": areas_by_id,
			"walkways": walkways_list,
			"walkways_by_id": walkways_by_id,
		}

	var d: Dictionary = data as Dictionary
	var raw_areas_v: Variant = d.get("areas", [])
	var raw_areas: Array = (raw_areas_v as Array) if (raw_areas_v is Array) else []
	for ar_v in raw_areas:
		if not (ar_v is Dictionary):
			continue
		var ar: Dictionary = ar_v as Dictionary
		var ring_raw_v: Variant = ar.get("outer_ring_local", [])
		if not (ring_raw_v is Array):
			continue
		var ring_raw: Array = ring_raw_v as Array
		if ring_raw.size() < 3:
			continue
		var ring_w: Array[Vector2] = []
		var sx: float = 0.0
		var sz: float = 0.0
		var area2: float = 0.0
		var n_ring: int = ring_raw.size()
		for i in range(n_ring):
			var p0: Array = ring_raw[i] as Array
			var p1: Array = ring_raw[(i + 1) % n_ring] as Array
			var wx: float = float(p0[0]) + chunk_center_xz.x
			var wz: float = float(p0[1]) + chunk_center_xz.y
			ring_w.append(Vector2(wx, wz))
			sx += wx
			sz += wz
			area2 += float(p0[0]) * float(p1[1]) - float(p1[0]) * float(p0[1])
		var ys_v: Variant = ar.get("outer_ring_y", [])
		var avg_y: float = 0.0
		if ys_v is Array and not (ys_v as Array).is_empty():
			var ys: Array = ys_v as Array
			for yv in ys:
				avg_y += float(yv)
			avg_y /= float(ys.size())
		var cw_x: float = sx / float(n_ring)
		var cw_z: float = sz / float(n_ring)
		var area_m2: float = absf(area2) * 0.5
		var osm_raw: String = str(ar.get("osm_id", ""))
		var osm_key: String = FacadeBuilder.clean_key(osm_raw if not osm_raw.is_empty() else "sinosm")
		var sig: String = "%s|%d|%d|%d|%d" % [
			osm_key, FacadeBuilder.q10(cw_x), FacadeBuilder.q10(cw_z), FacadeBuilder.q10(area_m2), n_ring
		]
		var sid: String = "plaza_%s_%06x" % [osm_key, FacadeBuilder.fnv1a_32(sig) & 0xFFFFFF]
		var rec: Dictionary = {
			"surface_id": sid,
			"osm_id": osm_raw,
			"zone_type": str(ar.get("zone_type", "plaza")),
			"name": str(ar.get("name", "")),
			"area_m2": area_m2,
			"avg_y": avg_y,
			"center_world": Vector2(cw_x, cw_z),
			"outer_ring_world_xz": ring_w,
		}
		areas_list.append(rec)
		areas_by_id[sid] = rec

	var raw_wks_v: Variant = d.get("walkways", [])
	var raw_wks: Array = (raw_wks_v as Array) if (raw_wks_v is Array) else []
	for wk_v in raw_wks:
		if not (wk_v is Dictionary):
			continue
		var wk: Dictionary = wk_v as Dictionary
		var pts_raw_v: Variant = wk.get("points_local", [])
		if not (pts_raw_v is Array):
			continue
		var pts_raw: Array = pts_raw_v as Array
		if pts_raw.size() < 2:
			continue
		var pts_w: Array[Vector2] = []
		var pts_y: Array[float] = []
		var sum_x: float = 0.0
		var sum_z: float = 0.0
		var length_m: float = 0.0
		for i in range(pts_raw.size()):
			var pt_v: Variant = pts_raw[i]
			if pt_v is Array and (pt_v as Array).size() >= 3:
				var pa: Array = pt_v as Array
				var wx: float = float(pa[0]) + chunk_center_xz.x
				var wz: float = float(pa[2]) + chunk_center_xz.y
				pts_w.append(Vector2(wx, wz))
				pts_y.append(float(pa[1]))
				sum_x += wx
				sum_z += wz
				if i > 0:
					var prev_a: Array = pts_raw[i - 1] as Array
					length_m += Vector2(float(pa[0]) - float(prev_a[0]), float(pa[2]) - float(prev_a[2])).length()
		if pts_w.size() < 2:
			continue
		var mid_x: float = sum_x / float(pts_w.size())
		var mid_z: float = sum_z / float(pts_w.size())
		var osm_wk_raw: String = str(wk.get("osm_id", ""))
		var osm_wk: String = FacadeBuilder.clean_key(osm_wk_raw if not osm_wk_raw.is_empty() else "sinosm")
		var sig_w: String = "%s|%d|%d|%d|%d" % [
			osm_wk, FacadeBuilder.q10(mid_x), FacadeBuilder.q10(mid_z), FacadeBuilder.q10(length_m), pts_w.size()
		]
		var wid: String = "acera_%s_%06x" % [osm_wk, FacadeBuilder.fnv1a_32(sig_w) & 0xFFFFFF]
		var w_rec: Dictionary = {
			"walkway_id": wid,
			"osm_id": osm_wk_raw,
			"kind": str(wk.get("kind", "footway")),
			"name": str(wk.get("name", "")),
			"width_m": float(wk.get("width_m", 2.0)),
			"points_world_xz": pts_w,
			"points_y": pts_y,
		}
		walkways_list.append(w_rec)
		walkways_by_id[wid] = w_rec

	return {
		"areas": areas_list,
		"areas_by_id": areas_by_id,
		"walkways": walkways_list,
		"walkways_by_id": walkways_by_id,
	}
