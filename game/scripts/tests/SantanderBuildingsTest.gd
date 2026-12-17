extends SceneTree
## Pruebas de reglas globales de fachadas, bajos, tejados 3D, hitos y determinismo.
## Uso: godot --headless --path game --script res://scripts/tests/SantanderBuildingsTest.gd

const ROOF_BUILDER := preload("res://scripts/assets/AutoRoofBuilder.gd")

var _failures: int = 0


func _check(cond: bool, msg: String) -> void:
	if cond:
		print("PASS ", msg)
	else:
		printerr("FAIL ", msg)
		_failures += 1


func _initialize() -> void:
	call_deferred("_run")


func _make_rect_part(w: float, d: float, floors: int, h_m: float, base_y: float = 0.0) -> Dictionary:
	var hw := w * 0.5
	var hd := d * 0.5
	return {
		"part_id": "test_part_1",
		"floors_cleaned": floors,
		"height_m": h_m,
		"base_elevation_m": base_y,
		"terrain_z_min_m": base_y,
		"terrain_z_max_m": base_y,
		"foundation_bottom_y_m": base_y - 2.0,
		"outer_ring_local": [
			[-hw, -hd],
			[hw, -hd],
			[hw, hd],
			[-hw, hd],
		],
	}


func _verify_bucket_cw_winding(bucket: Dictionary) -> int:
	var verts: PackedVector3Array = bucket.get("verts", PackedVector3Array()) as PackedVector3Array
	var norms: PackedVector3Array = bucket.get("norms", PackedVector3Array()) as PackedVector3Array
	var idx: PackedInt32Array = bucket.get("indices", PackedInt32Array()) as PackedInt32Array
	var bad: int = 0
	for i in range(0, idx.size(), 3):
		var v0: Vector3 = verts[idx[i]]
		var v1: Vector3 = verts[idx[i + 1]]
		var v2: Vector3 = verts[idx[i + 2]]
		var n0: Vector3 = norms[idx[i]]
		var c: Vector3 = (v1 - v0).cross(v2 - v0)
		if c.length_squared() > 1e-8 and c.dot(n0) >= 0.0:
			bad += 1
	return bad


func _run() -> void:
	var world_dir := WorldDataLoader.resolve_repo_path("data/processed/world")
	var cat := AssetCatalog.new()
	cat.texture_max_size = 256
	cat.ensure_loaded()

	var zones := ZoneMapInterpreter.new()
	zones.reload_all(WorldDataLoader.load_json(world_dir.path_join("world_index.json")))
	var manual_ids := zones.get_manual_facade_ids()

	var auto := AutoFacadeSystem.new()
	auto.reload(cat)
	_check(auto.enabled, "AutoFacadeSystem activo")

	# 1. Fachada multi-planta ancha + estrecha sintetica (reglas globales de alineacion y cotas)
	var flat_h := PackedFloat32Array()
	flat_h.resize(101 * 101)
	flat_h.fill(0.0)
	var synth_raw := {
		"buildings": [
			{
				"ref_catastro": "TEST_MULTI_001",
				"usage_catastro": "1_residential",
				"year_built": 1962,
				"parts": [_make_rect_part(8.4, 6.0, 4, 13.6)],
			},
			{
				"ref_catastro": "TEST_NARROW_002",
				"usage_catastro": "1_residential",
				"year_built": 1955,
				"parts": [_make_rect_part(1.90, 1.90, 4, 13.4)],
			},
		],
	}
	var res_multi: Dictionary = auto.compute_chunk_auto_facade_data(
		{
			"buildings": [synth_raw["buildings"][0]],
		},
		Vector2.ZERO, flat_h, cat, {}
	)
	var inst_multi: Dictionary = res_multi.get("instances", {}) as Dictionary
	var y_rows := {}
	for mid_v in inst_multi.keys():
		var mid: String = str(mid_v)
		if mid.begins_with("marco_vano_") or mid == "galeria_santander":
			for xf in (inst_multi[mid_v] as Array):
				var t: Transform3D = xf as Transform3D
				var yk: int = int(round(t.origin.y * 10.0))
				y_rows[yk] = true
				_check(t.origin.y >= -0.05 and t.origin.y <= 13.2, "vano multi-planta dentro de cota Y (%.2f)" % t.origin.y)
	_check(y_rows.size() >= 3, "edificio de 4 plantas genera >=3 filas de huecos (%d)" % y_rows.size())

	var res_narrow: Dictionary = auto.compute_chunk_auto_facade_data(
		{
			"buildings": [synth_raw["buildings"][1]],
		},
		Vector2.ZERO, flat_h, cat, {}
	)
	var inst_narrow: Dictionary = res_narrow.get("instances", {}) as Dictionary
	var narrow_s_count := 0
	var narrow_balc_count := 0
	for mid_v in inst_narrow.keys():
		var mid: String = str(mid_v)
		if mid == "marco_vano_s":
			narrow_s_count += (inst_narrow[mid_v] as Array).size()
		elif mid.begins_with("marco_vano_") or mid.begins_with("barandilla_") or mid == "galeria_santander":
			narrow_balc_count += (inst_narrow[mid_v] as Array).size()
	_check(narrow_s_count >= 6, "fachada estrecha (1.90m, 4 plantas) usa vanos 's' (%d)" % narrow_s_count)
	_check(narrow_balc_count == 0, "fachada estrecha (1.90m) no desborda con balcones/galerias (%d)" % narrow_balc_count)

	# 2. Chunks reales: bajos por frente de calle, cubiertas 3D, chimeneas e hitos intactos
	var test_chunks := ["c_28_11", "c_29_11", "c_30_12", "c_31_12"]
	var pb_counts := {
		"bajo_mod_portal_marco": 0,
		"bajo_mod_escaparate_tienda": 0,
		"bajo_mod_bar": 0,
		"bajo_mod_persiana": 0,
		"bajo_mod_ciego": 0,
	}
	var roof_totals := {
		"roof_count": 0,
		"plana": 0,
		"dos_aguas": 0,
		"cuatro_aguas": 0,
		"faldones_inset": 0,
		"chimney_count": 0,
	}
	var bad_winding := 0
	var checked_roof_tris := 0
	var c29_roof_counts := {}
	var medianera_bays := 0
	var comm_faces := 0
	var comm_commercial_bays := 0
	var res_faces := 0
	var res_commercial_bays := 0

	var excluded_refs := auto.get_excluded_catastro_refs()
	var c29_raw: Dictionary = {}
	var c29_center := Vector2.ZERO
	var c29_heights := PackedFloat32Array()
	var c29_rctx := {}

	for cid in test_chunks:
		var cdir := world_dir.path_join("chunks").path_join(cid)
		var raw_v: Variant = WorldDataLoader.load_json(cdir.path_join("buildings_and_pois.json"))
		if not (raw_v is Dictionary):
			_check(false, "carga buildings_and_pois.json de " + cid)
			continue
		var raw: Dictionary = raw_v as Dictionary
		var ca: Array = raw["chunk_center_world_xz"] as Array
		var center_xz := Vector2(float(ca[0]), float(ca[1]))
		var t_heights := WorldDataLoader.load_terrain_heights(cdir.path_join("terrain_mesh.bin"))
		var r_ctx := AutoFacadeSystem.build_road_context(cdir, center_xz)

		if cid == "c_29_11":
			c29_raw = raw
			c29_center = center_xz
			c29_heights = t_heights
			c29_rctx = r_ctx

		var af_res := auto.compute_chunk_auto_facade_data(raw, center_xz, t_heights, cat, manual_ids, r_ctx)
		var af_inst := af_res.get("instances", {}) as Dictionary
		for mk in pb_counts.keys():
			if af_inst.has(mk):
				pb_counts[mk] = int(pb_counts[mk]) + (af_inst[mk] as Array).size()

		# Comprobar que ninguna medianera expuesta/oculta recibe modulos de bajos y comparar densidad comercial vs residencial
		var ex := FacadeBuilder.extract_chunk_facades(raw, center_xz, {}, auto.min_wall_face_width_m)
		var sh := auto._build_part_spatial_hash(ex.get("part_volumes", []) as Array)
		var poi_pts := auto._extract_chunk_poi_points(raw, center_xz)
		for fv in (ex.get("faces_list", []) as Array):
			var face: Dictionary = fv as Dictionary
			var b_key := str(face["building_key"])
			if excluded_refs.has(b_key) or manual_ids.has(str(face["face_id"])):
				continue
			var occ := auto._analyze_face_occlusion(face, sh)
			if bool(occ["skip"]):
				continue
			face["_auto_min_opening_y"] = float(occ["min_opening_y"])
			face["_auto_exposed_medianera"] = bool(occ.get("exposed_medianera", false))
			var mw := face["mid_world"] as Vector3
			var g_mid := AutoFacadeSystem._sample_heights_local(mw.x - center_xz.x, mw.z - center_xz.y, t_heights)
			var st := auto._evaluate_street_facing(face, g_mid, r_ctx, sh, poi_pts)
			var f_seed := FacadeBuilder.fnv1a_32(b_key + "|" + str(face["face_id"]))
			var b_seed := FacadeBuilder.fnv1a_32(b_key)
			var bays: Array[Dictionary] = []
			if bool(st["is_street_face"]) and not bool(face["_auto_exposed_medianera"]):
				bays = auto._build_ground_bays_for_face(
					face, f_seed, b_seed, int(face["floors"]), str(face.get("usage", "")),
					bool(face.get("is_commercial", false)),
					auto._is_industrial_usage(str(face.get("usage", "")).to_lower()),
					false, st, g_mid, "aplique_farol"
				)
			if bool(face["_auto_exposed_medianera"]) and not bays.is_empty():
				medianera_bays += bays.size()
			var pois_arr := face.get("pois", []) as Array
			if bool(st["is_street_face"]) and pois_arr.is_empty() and float(face["width_m"]) >= 4.0 and int(face["floors"]) >= 3:
				var c_score := float(st["commercial_score"])
				var c_cnt := 0
				for bdict in bays:
					if str(bdict["tipo"]) in ["tienda", "bar"]:
						c_cnt += 1
				if c_score >= 0.72:
					comm_faces += 1
					comm_commercial_bays += c_cnt
				elif c_score < 0.42:
					res_faces += 1
					res_commercial_bays += c_cnt

		var r_res := ROOF_BUILDER.compute_chunk_roof_arrays(raw, excluded_refs)
		var r_stats := r_res.get("stats", {}) as Dictionary
		for rk in roof_totals.keys():
			roof_totals[rk] = int(roof_totals[rk]) + int(r_stats.get(rk, 0))
		if cid == "c_29_11" or cid == "c_28_11":
			for sb in ["terracotta", "slate", "trim"]:
				var bucket := r_res.get(sb, {}) as Dictionary
				var v_cnt: int = (bucket.get("verts", PackedVector3Array()) as PackedVector3Array).size()
				var i_cnt: int = (bucket.get("indices", PackedInt32Array()) as PackedInt32Array).size()
				if cid == "c_29_11":
					c29_roof_counts[sb] = v_cnt
				checked_roof_tris += int(i_cnt / 3)
				bad_winding += _verify_bucket_cw_winding(bucket)

		# Hitos excluidos no deben recibir ni fachadas ni cubiertas automaticas
		var lm_buildings := []
		for bv in (raw.get("buildings", []) as Array):
			var bd := bv as Dictionary
			var rk := FacadeBuilder.clean_key(str(bd.get("ref_catastro", bd.get("id", ""))))
			if excluded_refs.has(rk):
				lm_buildings.append(bd)
		if not lm_buildings.is_empty():
			var lm_raw := {"buildings": lm_buildings}
			var lm_af := auto.compute_chunk_auto_facade_data(lm_raw, center_xz, t_heights, cat, manual_ids, r_ctx)
			var lm_roof := ROOF_BUILDER.compute_chunk_roof_arrays(lm_raw, excluded_refs)
			_check(int(lm_af["face_count"]) == 0, cid + " hitos excluidos sin fachadas auto (%d)" % int(lm_af["face_count"]))
			_check(int(lm_roof["stats"]["roof_count"]) == 0, cid + " hitos excluidos sin tejados auto (%d)" % int(lm_roof["stats"]["roof_count"]))

	for mk in pb_counts.keys():
		_check(int(pb_counts[mk]) > 0, "modulo de bajo '%s' presente en ciudad (%d)" % [mk, int(pb_counts[mk])])
	_check(medianera_bays == 0, "0 modulos de bajos colocados en medianeras vistas (%d)" % medianera_bays)
	var comm_rate := float(comm_commercial_bays) / float(maxi(1, comm_faces))
	var res_rate := float(res_commercial_bays) / float(maxi(1, res_faces))
	_check(comm_faces > 10 and res_faces > 10 and comm_rate > res_rate * 2.0, "calles comerciales (%.2f/cara) > residenciales (%.2f/cara)" % [comm_rate, res_rate])

	_check(int(roof_totals["roof_count"]) >= 500, "tejados 3D generados >= 500 (%d)" % int(roof_totals["roof_count"]))
	_check(int(roof_totals["plana"]) > 0, "cubiertas planas generadas (%d)" % int(roof_totals["plana"]))
	_check(int(roof_totals["dos_aguas"]) > 0, "cubiertas a dos aguas generadas (%d)" % int(roof_totals["dos_aguas"]))
	_check(int(roof_totals["cuatro_aguas"]) > 0, "cubiertas a cuatro aguas generadas (%d)" % int(roof_totals["cuatro_aguas"]))
	_check(int(roof_totals["faldones_inset"]) > 0, "cubiertas por faldones irregulares (%d)" % int(roof_totals["faldones_inset"]))
	var chim_ratio := float(roof_totals["chimney_count"]) / float(maxi(1, int(roof_totals["roof_count"])))
	_check(chim_ratio > 0.03 and chim_ratio < 0.50, "chimeneas ocasionales sin saturar bloques (%.3f, total %d)" % [chim_ratio, int(roof_totals["chimney_count"])])
	for sb in ["terracotta", "slate", "trim"]:
		_check(int(c29_roof_counts.get(sb, 0)) > 500, "c_29_11 geometria '%s' > 500 vertices (%d)" % [sb, int(c29_roof_counts.get(sb, 0))])
	_check(checked_roof_tris > 2000, "c_28_11 + c_29_11 triangulos de cubierta verificados > 2000 (%d)" % checked_roof_tris)
	_check(bad_winding == 0, "triangulos de cubierta con orientacion CW frontal correcta (errores=%d, tris=%d)" % [bad_winding, checked_roof_tris])

	# 3. Determinismo exacto al recargar / regenerar c_29_11
	var run1_af := auto.compute_chunk_auto_facade_data(c29_raw, c29_center, c29_heights, cat, manual_ids, c29_rctx)
	var run2_af := auto.compute_chunk_auto_facade_data(c29_raw, c29_center, c29_heights, cat, manual_ids, c29_rctx)
	var det_ok := int(run1_af["face_count"]) == int(run2_af["face_count"])
	var i1 := run1_af.get("instances", {}) as Dictionary
	var i2 := run2_af.get("instances", {}) as Dictionary
	if i1.size() != i2.size():
		det_ok = false
	else:
		for mk in i1.keys():
			if not i2.has(mk) or (i1[mk] as Array).size() != (i2[mk] as Array).size():
				det_ok = false
				break
			var a1 := i1[mk] as Array
			var a2 := i2[mk] as Array
			for idx in range(mini(25, a1.size())):
				if not (a1[idx] as Transform3D).is_equal_approx(a2[idx] as Transform3D):
					det_ok = false
					break
	var run1_r := ROOF_BUILDER.compute_chunk_roof_arrays(c29_raw, excluded_refs)
	var run2_r := ROOF_BUILDER.compute_chunk_roof_arrays(c29_raw, excluded_refs)
	for sb in ["terracotta", "slate", "trim"]:
		var b1 := run1_r[sb] as Dictionary
		var b2 := run2_r[sb] as Dictionary
		if (b1["verts"] as PackedVector3Array).size() != (b2["verts"] as PackedVector3Array).size() or (b1["indices"] as PackedInt32Array).size() != (b2["indices"] as PackedInt32Array).size():
			det_ok = false
	_check(det_ok, "determinismo exacto al regenerar fachadas, bajos y tejados en c_29_11")

	# 4. Montaje real de AutoRoofs en WorldChunk con AABB no nulo
	var ch_test := WorldChunk.new()
	var mats_test: Array[Material] = []
	for _mi in range(12):
		mats_test.append(StandardMaterial3D.new())
	ch_test.apply_precomputed_auto_roofs(run1_r, mats_test, {"buildings": true})
	var roof_node := ch_test.get_node_or_null("AutoRoofs") as MeshInstance3D
	_check(roof_node != null and roof_node.mesh != null, "WorldChunk monta nodo MeshInstance3D AutoRoofs")
	if roof_node != null and roof_node.mesh != null:
		var sc: int = roof_node.mesh.get_surface_count()
		var r_aabb: AABB = roof_node.mesh.get_aabb()
		_check(sc >= 2, "AutoRoofs tiene >= 2 superficies (%d)" % sc)
		_check(r_aabb.size.x > 20.0 and r_aabb.size.y > 1.0 and r_aabb.size.z > 20.0, "AutoRoofs tiene AABB volumetrico no nulo (%s)" % str(r_aabb.size))
	ch_test.free()

	print("SantanderBuildings failures: ", _failures)
	quit(0 if _failures == 0 else 1)
