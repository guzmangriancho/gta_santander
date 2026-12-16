class_name ZoneMapInterpreter
extends RefCounted

## Interprete modular de las 5 capas JSON en assets/mapa/zonas/<zona>/<subzona>/:
## objetos.json, tramos.json, fachadas.json, superficies.json y areas.json.
## Soporta carpeta override aislada para pruebas sin ensuciar assets/mapa/zonas/.

const ZONAS_INDEX_REL := "assets/mapa/indice_zonas.json"
const ZONAS_DIR_REL := "assets/mapa/zonas"

var _grid_origin_xz := Vector2(-14692.0, 5940.0)
var _chunk_size_m := 500.0
var _grid_nx := 44
var _grid_ny := 20

var _objetos_by_chunk: Dictionary = {}
var _tramos_by_chunk: Dictionary = {}
var _tramos_by_walkway_id: Dictionary = {}
var _superficies_by_chunk: Dictionary = {}
var _superficies_by_surface_id: Dictionary = {}
var _superficies_by_walkway_id: Dictionary = {}
var _areas_by_chunk: Dictionary = {}
var _fachadas_by_face_id: Dictionary = {}
var _narrow_wall_bkeys: Dictionary = {}
var _active_facade_bkeys: Dictionary = {}

var active_zones: Array[String] = []
var total_rules_loaded: int = 0


static func resolve_mapa_root() -> String:
	var repo_mapa := WorldDataLoader.resolve_repo_path("assets/mapa")
	if DirAccess.dir_exists_absolute(repo_mapa):
		return repo_mapa
	return AssetCatalog.resolve_asset_path("assets/mapa")


func reload_all(world_idx: Dictionary, override_mapa_dir: String = "") -> Dictionary:
	var gxy: Array = world_idx.get("grid_size_x_y", [44, 20])
	_grid_nx = int(gxy[0])
	_grid_ny = int(gxy[1])
	_chunk_size_m = float(world_idx.get("chunk_size_m", 500.0))
	var wb: Array = world_idx.get("world_bounds_xz", [-14692.0, 7308.0, -4060.0, 5940.0])
	_grid_origin_xz = Vector2(float(wb[0]), float(wb[3]))

	_objetos_by_chunk.clear()
	_tramos_by_chunk.clear()
	_tramos_by_walkway_id.clear()
	_superficies_by_chunk.clear()
	_superficies_by_surface_id.clear()
	_superficies_by_walkway_id.clear()
	_areas_by_chunk.clear()
	_fachadas_by_face_id.clear()
	_active_facade_bkeys.clear()
	_narrow_wall_bkeys.clear()
	active_zones.clear()
	total_rules_loaded = 0

	var mapa_root := override_mapa_dir if not override_mapa_dir.is_empty() else resolve_mapa_root()
	var idx_abs := mapa_root.path_join("indice_zonas.json")
	var zonas_base := mapa_root.path_join("zonas")

	var disabled_map: Dictionary = {}
	var ordered_zones: Array[String] = []

	var idx_data: Variant = WorldDataLoader.load_json(idx_abs)
	if idx_data is Dictionary and (idx_data as Dictionary).get("zonas") is Array:
		for item in ((idx_data as Dictionary)["zonas"] as Array):
			if item is String:
				var s: String = str(item).strip_edges().replace("\\", "/")
				if not s.is_empty() and not ordered_zones.has(s):
					ordered_zones.append(s)
			elif item is Dictionary:
				var d: Dictionary = item as Dictionary
				var route: String = str(d.get("ruta", d.get("id", ""))).strip_edges().replace("\\", "/")
				if route.is_empty():
					continue
				if bool(d.get("activa", true)):
					if not ordered_zones.has(route):
						ordered_zones.append(route)
				else:
					disabled_map[route] = true

	for scanned in _scan_subzones_on_disk(zonas_base):
		if not disabled_map.has(scanned) and not ordered_zones.has(scanned):
			ordered_zones.append(scanned)

	for zone_rel in ordered_zones:
		var z_dir := zonas_base.path_join(zone_rel)
		if not DirAccess.dir_exists_absolute(z_dir):
			continue
		var z_meta: Variant = WorldDataLoader.load_json(z_dir.path_join("zona.json"))
		if z_meta is Dictionary and not bool((z_meta as Dictionary).get("activa", true)):
			continue
		active_zones.append(zone_rel)
		_load_zone_folder(zone_rel, z_dir)

	return {
		"zones": active_zones.size(),
		"rules": total_rules_loaded,
		"chunks_touched": _all_touched_chunk_ids().size(),
	}


func get_manual_facade_ids() -> Dictionary:
	return _fachadas_by_face_id


func get_pedestrian_material_rules(chunk: WorldChunk) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for rule: Dictionary in _superficies_by_chunk.get(chunk.chunk_id, []):
		if str(rule.get("aplicacion", "")) == "malla_peatonal":
			out.append(rule)
	return out


func has_entries_for_chunk(chunk: WorldChunk) -> bool:
	var cid := chunk.chunk_id
	if _objetos_by_chunk.has(cid) or _tramos_by_chunk.has(cid) or _superficies_by_chunk.has(cid) or _areas_by_chunk.has(cid):
		return true
	if not _active_facade_bkeys.is_empty() and chunk.building_count > 0:
		return true
	if not _superficies_by_surface_id.is_empty() or not _superficies_by_walkway_id.is_empty() or not _tramos_by_walkway_id.is_empty():
		return true
	return false


# Visual classification only: zone colliders remain independent of the F1 layer.
const BUILDING_MODELS := {
	"ayuntamiento": true, "banco_santander": true, "casino_sardinero": true,
	"catedral_casco": true, "centro_botin": true, "faro_cabo_mayor": true,
	"mercado_esperanza": true, "mortera_atalaya": true, "mortera_iglesia": true,
	"mortera_palacio": true, "museo_maritimo": true, "palacio_de_deportes": true,
	"palacio_festivales": true, "palacio_magdalena": true, "plaza_porticada": true,
}


func build_chunk_overlay(
	chunk: WorldChunk,
	catalog: AssetCatalog,
	space_state: PhysicsDirectSpaceState3D,
	height_fallback_fn: Callable = Callable()
) -> Dictionary:
	var instances: Dictionary = {}
	var overlay_meshes: Array = []
	var facade_meshes: Array = []
	var facade_instances: Dictionary = {}
	var placed_items: Array = []
	var cid := chunk.chunk_id

	var sampler: Callable = func(wx: float, wz: float) -> float:
		if chunk.is_world_xz_inside(wx, wz):
			return chunk.sample_surface_y_world(wx, wz, space_state)
		if height_fallback_fn.is_valid():
			return float(height_fallback_fn.call(wx, wz, space_state))
		return chunk.sample_surface_y_world(wx, wz, space_state)

	var ped_loaded := false
	var ped_data: Dictionary = {}
	var get_ped := func() -> Dictionary:
		if not ped_loaded:
			ped_loaded = true
			ped_data = chunk.ensure_pedestrian_surfaces_loaded()
		return ped_data

	# 1. objetos.json
	var objs_v: Variant = _objetos_by_chunk.get(cid, [])
	if objs_v is Array:
		for obj_v in (objs_v as Array):
			if obj_v is Dictionary:
				_build_objeto(obj_v as Dictionary, catalog, sampler, instances, placed_items)

	# 2. tramos.json (por coordenadas en chunk y por walkway_id estable)
	var tramos_v: Variant = _tramos_by_chunk.get(cid, [])
	if tramos_v is Array:
		for tramo_v in (tramos_v as Array):
			if tramo_v is Dictionary:
				_build_tramo(tramo_v as Dictionary, chunk, catalog, sampler, instances, placed_items)

	if not _tramos_by_walkway_id.is_empty():
		var pd := get_ped.call() as Dictionary
		var wks_by_id: Dictionary = pd.get("walkways_by_id", {})
		for wid in _tramos_by_walkway_id.keys():
			if wks_by_id.has(wid):
				for tramo_w in (_tramos_by_walkway_id[wid] as Array):
					_build_tramo(tramo_w as Dictionary, chunk, catalog, sampler, instances, placed_items)

	# 3. superficies.json (coordenadas, surface_id y walkway_id estable)
	var sups_v: Variant = _superficies_by_chunk.get(cid, [])
	if sups_v is Array:
		for sup_v in (sups_v as Array):
			if sup_v is Dictionary:
				_build_superficie(sup_v as Dictionary, chunk, catalog, sampler, overlay_meshes, placed_items)

	if not _superficies_by_surface_id.is_empty() or not _superficies_by_walkway_id.is_empty():
		var pd2 := get_ped.call() as Dictionary
		var areas_id: Dictionary = pd2.get("areas_by_id", {})
		for sid in _superficies_by_surface_id.keys():
			if areas_id.has(sid):
				for s_item in (_superficies_by_surface_id[sid] as Array):
					_build_superficie(s_item as Dictionary, chunk, catalog, sampler, overlay_meshes, placed_items)
		var wks_id: Dictionary = pd2.get("walkways_by_id", {})
		for wid2 in _superficies_by_walkway_id.keys():
			if wks_id.has(wid2):
				for s_item2 in (_superficies_by_walkway_id[wid2] as Array):
					_build_superficie(s_item2 as Dictionary, chunk, catalog, sampler, overlay_meshes, placed_items)

	# 4. areas.json
	var areas_v: Variant = _areas_by_chunk.get(cid, [])
	if areas_v is Array:
		for area_v in (areas_v as Array):
			if area_v is Dictionary:
				_build_area(area_v as Dictionary, chunk, catalog, sampler, instances, placed_items)

	# 5. fachadas.json (batching de quads por material para reducir draw calls)
	if not _active_facade_bkeys.is_empty() and chunk.building_count > 0:
		var wall_quads: Dictionary = {}
		var by_id := chunk.get_manual_facade_faces(_active_facade_bkeys)
		if not _narrow_wall_bkeys.is_empty():
			var narrow_by_id := chunk.get_narrow_wall_faces(_narrow_wall_bkeys)
			if not narrow_by_id.is_empty():
				by_id = by_id.merged(narrow_by_id)
		for face_id_v in by_id.keys():
			var face_id := str(face_id_v)
			if _fachadas_by_face_id.has(face_id):
				var rule: Dictionary = _fachadas_by_face_id[face_id] as Dictionary
				var fdict: Dictionary = by_id[face_id] as Dictionary
				# Los paños estrechos son revestimiento, nunca vanos o portales.
				var dressing := rule
				if float(fdict["width_m"]) < FacadeBuilder.MIN_FACE_WIDTH_M:
					if not bool(rule.get("pano_estrecho", false)):
						continue
					dressing = {"pisos_material": rule.get("pisos_material", ""), "color": rule.get("color", "#FFFFFF")}
				FacadeBuilder.build_facade_dressing(
					fdict, dressing, catalog, sampler, facade_meshes, facade_instances, wall_quads
				)
				placed_items.append({
					"layer": "fachadas",
					"face_id": face_id,
					"zone": str(rule.get("_zone", "")),
					"pos": fdict.get("mid_world", Vector3.ZERO),
				})
		FacadeBuilder.flush_wall_quad_batches(wall_quads, facade_meshes)

	return {
		"instances": instances,
		"overlay_meshes": overlay_meshes,
		"facade_meshes": facade_meshes,
		"facade_instances": facade_instances,
		"placed_items": placed_items,
	}


func build_standalone_overlay(
	rules_by_layer: Dictionary,
	facades_by_id: Dictionary,
	catalog: AssetCatalog,
	height_sampler: Callable
) -> Dictionary:
	## Permite ejecutar pruebas aisladas con caras sinteticas y rampas sin tocar chunk binaries.
	var instances: Dictionary = {}
	var overlay_meshes: Array = []
	var facade_meshes: Array = []
	var facade_instances: Dictionary = {}
	var placed_items: Array = []

	for obj_v in (rules_by_layer.get("objetos", []) as Array):
		if obj_v is Dictionary:
			_build_objeto(obj_v as Dictionary, catalog, height_sampler, instances, placed_items)

	for tramo_v in (rules_by_layer.get("tramos", []) as Array):
		if tramo_v is Dictionary:
			_build_tramo(tramo_v as Dictionary, null, catalog, height_sampler, instances, placed_items)

	for sup_v in (rules_by_layer.get("superficies", []) as Array):
		if sup_v is Dictionary:
			_build_superficie(sup_v as Dictionary, null, catalog, height_sampler, overlay_meshes, placed_items)

	for fac_v in (rules_by_layer.get("fachadas", []) as Array):
		if not (fac_v is Dictionary):
			continue
		var frule: Dictionary = fac_v as Dictionary
		var fid := str(frule.get("face_id", ""))
		if facades_by_id.has(fid):
			FacadeBuilder.build_facade_dressing(
				facades_by_id[fid] as Dictionary, frule, catalog, height_sampler, facade_meshes, facade_instances
			)
			placed_items.append({"layer": "fachadas", "face_id": fid, "zone": "test"})

	return {
		"instances": instances,
		"overlay_meshes": overlay_meshes,
		"facade_meshes": facade_meshes,
		"facade_instances": facade_instances,
		"placed_items": placed_items,
	}


func _load_zone_folder(zone_rel: String, z_dir: String) -> void:
	for obj_v in _read_layer_items(z_dir.path_join("objetos.json"), "objetos"):
		if not (obj_v is Dictionary):
			continue
		var obj: Dictionary = obj_v as Dictionary
		obj["_zone"] = zone_rel
		var pos_v: Variant = obj.get("pos_xz")
		if pos_v is Array and (pos_v as Array).size() >= 2:
			var pos_xz: Array = pos_v as Array
			var cid := _chunk_id_for_xz(float(pos_xz[0]), float(pos_xz[1]))
			if not cid.is_empty():
				_push_bucket(_objetos_by_chunk, cid, obj)
				total_rules_loaded += 1

	for tramo_v in _read_layer_items(z_dir.path_join("tramos.json"), "tramos"):
		if not (tramo_v is Dictionary):
			continue
		var tramo: Dictionary = tramo_v as Dictionary
		tramo["_zone"] = zone_rel
		var wk := str(tramo.get("walkway_id", ""))
		var pts_v: Variant = tramo.get("puntos_xz")
		if pts_v is Array and not (pts_v as Array).is_empty():
			var pts_a: Array = pts_v as Array
			if pts_a[0] is Array and (pts_a[0] as Array).size() >= 2:
				var p0: Array = pts_a[0] as Array
				var cid := _chunk_id_for_xz(float(p0[0]), float(p0[1]))
				if not cid.is_empty():
					_push_bucket(_tramos_by_chunk, cid, tramo)
					total_rules_loaded += 1
					continue
		if not wk.is_empty():
			_push_bucket(_tramos_by_walkway_id, wk, tramo)
			total_rules_loaded += 1

	for fac_v in _read_layer_items(z_dir.path_join("fachadas.json"), "fachadas"):
		if not (fac_v is Dictionary):
			continue
		var fac: Dictionary = fac_v as Dictionary
		var fid := str(fac.get("face_id", ""))
		if fid.is_empty():
			continue
		fac["_zone"] = zone_rel
		_fachadas_by_face_id[fid] = fac
		if fid.begins_with("edif_"):
			var body := fid.substr(5)
			# Match the final cardinal and hash, not underscores inside a key.
			var hash_sep := body.rfind("_")
			var us_idx := body.left(hash_sep).rfind("_") if hash_sep >= 0 else -1
			if us_idx > 0:
				var bkey := body.substr(0, us_idx)
				_active_facade_bkeys[bkey] = true
				if bool(fac.get("pano_estrecho", false)):
					_narrow_wall_bkeys[bkey] = true
		total_rules_loaded += 1

	for sup_v in _read_layer_items(z_dir.path_join("superficies.json"), "superficies"):
		if not (sup_v is Dictionary):
			continue
		var sup: Dictionary = sup_v as Dictionary
		sup["_zone"] = zone_rel
		if str(sup.get("aplicacion", "")) == "atlas_suelo":
			continue
		if str(sup.get("aplicacion", "")) == "malla_peatonal":
			var mesh_chunk := str(sup.get("chunk", ""))
			if not mesh_chunk.is_empty():
				_push_bucket(_superficies_by_chunk, mesh_chunk, sup)
				total_rules_loaded += 1
			continue
		var strip_pts := _extract_2d_array(sup.get("franja_puntos_xz", []))
		if not strip_pts.is_empty():
			var cid := _chunk_id_for_xz(strip_pts[0].x, strip_pts[0].y)
			if not cid.is_empty():
				_push_bucket(_superficies_by_chunk, cid, sup)
				total_rules_loaded += 1
				continue
		var poly_pts := _extract_2d_array(sup.get("poligono_xz", []))
		if not poly_pts.is_empty():
			var c := _poly_centroid_v2(poly_pts)
			var cid_p := _chunk_id_for_xz(c.x, c.y)
			if not cid_p.is_empty():
				_push_bucket(_superficies_by_chunk, cid_p, sup)
				total_rules_loaded += 1
				continue
		var sid := str(sup.get("surface_id", ""))
		if not sid.is_empty():
			_push_bucket(_superficies_by_surface_id, sid, sup)
			total_rules_loaded += 1
			continue
		var wk2 := str(sup.get("walkway_id", ""))
		if not wk2.is_empty():
			_push_bucket(_superficies_by_walkway_id, wk2, sup)
			total_rules_loaded += 1

	for ar_v in _read_layer_items(z_dir.path_join("areas.json"), "areas"):
		if not (ar_v is Dictionary):
			continue
		var ar: Dictionary = ar_v as Dictionary
		ar["_zone"] = zone_rel
		var poly_raw: Variant = ar.get("poligono_xz")
		if poly_raw is Array and (poly_raw as Array).size() >= 3:
			var centroid := _poly_centroid_arr(poly_raw as Array)
			var cid_a := _chunk_id_for_xz(centroid.x, centroid.y)
			if not cid_a.is_empty():
				_push_bucket(_areas_by_chunk, cid_a, ar)
				total_rules_loaded += 1


func _build_objeto(
	obj: Dictionary,
	catalog: AssetCatalog,
	sampler: Callable,
	out_instances: Dictionary,
	out_placed: Array
) -> void:
	var asset_id := str(obj.get("asset_id", ""))
	if asset_id.is_empty() or not catalog.has_model(asset_id):
		return
	var p_v: Variant = obj.get("pos_xz", [0.0, 0.0])
	if not (p_v is Array) or (p_v as Array).size() < 2:
		return
	var p_arr: Array = p_v as Array
	var wx: float = float(p_arr[0])
	var wz: float = float(p_arr[1])
	var y_off: float = float(obj.get("y_offset", 0.0))
	var snap: bool = bool(obj.get("snap_to_ground", true))
	var wy: float = (float(sampler.call(wx, wz)) if snap else 0.0) + y_off
	var rot_deg: float = float(obj.get("rot_deg", 0.0))
	var sc: Vector3 = _parse_scale(obj.get("scale", 1.0))

	var b: Basis = Basis(Vector3.UP, deg_to_rad(rot_deg)).scaled(sc)
	var xf := Transform3D(b, Vector3(wx, wy, wz))
	var story_group := str(obj.get("story_group", ""))
	if story_group.is_empty():
		_add_instance(out_instances, asset_id, xf)
	out_placed.append({
		"layer": "objetos",
		"id": str(obj.get("id", asset_id)),
		"asset_id": asset_id,
		"zone": str(obj.get("_zone", "")),
		"pos": Vector3(wx, wy, wz),
		"is_building": bool(obj.get("is_building", BUILDING_MODELS.has(asset_id))),
		"collision_asset_id": str(obj.get("collision_asset_id", "")),
		"collision_layer": int(obj.get("collision_layer", 4)),
		"transform_world": xf,
		"story_group": story_group,
	})


func _build_tramo(
	tramo: Dictionary,
	chunk: WorldChunk,
	catalog: AssetCatalog,
	sampler: Callable,
	out_instances: Dictionary,
	out_placed: Array
) -> void:
	var pts2d: Array[Vector2] = _resolve_polyline_points(tramo, chunk)
	if pts2d.size() < 2:
		return

	var snap: bool = bool(tramo.get("snap_to_ground", true))
	var y_off: float = float(tramo.get("y_offset", 0.0))
	var spec_name := str(tramo.get("conjunto", tramo.get("tipo", tramo.get("asset_id", ""))))
	var spec := catalog.resolve_conjunto_spec(spec_name)
	if spec.is_empty():
		return

	var s_type := str(spec.get("type", ""))
	if s_type == "segmented_railing":
		var post_id := str(spec["post_id"])
		var double_id := str(spec["span_double_id"])
		var single_id := str(spec["span_single_id"])
		var pretil_id := str(spec["pretil_id"])
		var d_len: float = float(spec["double_m"])
		var s_len: float = float(spec["single_m"])
		var use_pretil: bool = bool(tramo.get("pretil", false))
		var post_positions: Array[Vector3] = []
		# Optional surveyed elevations, on the same point list. Null preserves
		# the usual surface snap for portions without an explicit source height.
		var grades_v: Variant = tramo.get("cotas_y", [])
		var grades: Array = grades_v if grades_v is Array and grades_v.size() == pts2d.size() else []

		for seg_i in range(pts2d.size() - 1):
			var a2: Vector2 = pts2d[seg_i]
			var b2: Vector2 = pts2d[seg_i + 1]
			var seg_xz: Vector2 = b2 - a2
			var total_horiz: float = seg_xz.length()
			if total_horiz < 0.4:
				continue
			var dir2: Vector2 = seg_xz / total_horiz

			var have_a := not grades.is_empty() and (grades[seg_i] is float or grades[seg_i] is int)
			var have_b := not grades.is_empty() and (grades[seg_i + 1] is float or grades[seg_i + 1] is int)
			var explicit_span := have_a or have_b
			var ya: float = (float(grades[seg_i]) if have_a else float(sampler.call(a2.x, a2.y)) if snap else 0.0) + y_off
			var yb := ya
			if explicit_span:
				yb = (float(grades[seg_i + 1]) if have_b else float(sampler.call(b2.x, b2.y)) if snap else 0.0) + y_off
			var p3a := Vector3(a2.x, ya, a2.y)
			_place_post_dedup(post_positions, p3a, dir2, out_instances, post_id)

			var spans := _decompose_railing_spans(total_horiz, d_len, s_len)
			var cur_d: float = 0.0
			for sp_v in spans:
				var sp: Dictionary = sp_v as Dictionary
				var span_m: float = float(sp["length"])
				var kind := str(sp["kind"])
				var t0: float = cur_d / total_horiz
				var t1: float = minf(1.0, (cur_d + span_m) / total_horiz)
				var sp_start2: Vector2 = a2.lerp(b2, t0)
				var sp_end2: Vector2 = a2.lerp(b2, t1)
				var sy0: float = (float(sampler.call(sp_start2.x, sp_start2.y)) if snap else ya) + y_off
				var sy1: float = (float(sampler.call(sp_end2.x, sp_end2.y)) if snap else ya) + y_off
				if explicit_span:
					sy0 = lerpf(ya, yb, t0)
					sy1 = lerpf(ya, yb, t1)
				var q0 := Vector3(sp_start2.x, sy0, sp_start2.y)
				var q1 := Vector3(sp_end2.x, sy1, sp_end2.y)

				var nominal_m: float = d_len if kind == "double" else s_len
				var model_span := double_id if kind == "double" else single_id
				var diff_3d: Vector3 = q1 - q0
				var horiz_len: float = Vector2(diff_3d.x, diff_3d.z).length()
				if horiz_len >= 0.25:
					# Shear afin: los barrotes mantienen Y vertical estricto mientras X conecta q0->q1 en rampa.
					var span_basis := _sloped_railing_basis(diff_3d, nominal_m, dir2)
					_add_instance(out_instances, model_span, Transform3D(span_basis, q0))
					if use_pretil and catalog.has_model(pretil_id):
						var pretil_basis := _sloped_railing_basis(diff_3d, d_len, dir2)
						_add_instance(out_instances, pretil_id, Transform3D(pretil_basis, q0))

				cur_d += span_m
				_place_post_dedup(post_positions, q1, dir2, out_instances, post_id)

		out_placed.append({
			"layer": "tramos",
			"id": str(tramo.get("id", spec_name)),
			"conjunto": spec_name,
			"zone": str(tramo.get("_zone", "")),
			"pos": Vector3(pts2d[0].x, float(sampler.call(pts2d[0].x, pts2d[0].y)) + y_off, pts2d[0].y),
		})
		return

	var step_m: float = float(tramo.get("paso_m", spec.get("step_m", 2.0)))
	var seg_model := str(spec.get("segment_id", ""))
	if seg_model.is_empty() or not catalog.has_model(seg_model):
		return
	var rot_off: float = float(tramo.get("rot_offset_deg", 0.0))
	for seg_i in range(pts2d.size() - 1):
		var a2: Vector2 = pts2d[seg_i]
		var b2: Vector2 = pts2d[seg_i + 1]
		var d2: Vector2 = b2 - a2
		var length_m: float = d2.length()
		if length_m < 0.2:
			continue
		var dir2: Vector2 = d2 / length_m
		var yaw: float = atan2(dir2.x, dir2.y) + deg_to_rad(rot_off)
		var d: float = 0.5 * step_m
		while d <= length_m - 0.15:
			var p2: Vector2 = a2 + dir2 * d
			var py: float = (float(sampler.call(p2.x, p2.y)) if snap else 0.0) + y_off
			var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(p2.x, py, p2.y))
			_add_instance(out_instances, seg_model, xf)
			d += step_m

	out_placed.append({
		"layer": "tramos",
		"id": str(tramo.get("id", spec_name)),
		"conjunto": spec_name,
		"zone": str(tramo.get("_zone", "")),
		"pos": Vector3(pts2d[0].x, float(sampler.call(pts2d[0].x, pts2d[0].y)) + y_off, pts2d[0].y),
	})


func _build_superficie(
	sup: Dictionary,
	chunk: WorldChunk,
	catalog: AssetCatalog,
	sampler: Callable,
	out_meshes: Array,
	out_placed: Array
) -> void:
	if str(sup.get("aplicacion", "")) in ["malla_peatonal", "atlas_suelo"]:
		return # El acabado ya vive en la malla física o en el terreno.
	var mat_id := str(sup.get("material", sup.get("textura_id", "tex_baldosa")))
	if mat_id.is_empty() or not catalog.has_material_or_texture(mat_id):
		return
	var uv_off_v: Variant = sup.get("uv_offset", [0.0, 0.0])
	var uv_off := Vector2.ZERO
	if uv_off_v is Array and (uv_off_v as Array).size() >= 2:
		var oa: Array = uv_off_v as Array
		uv_off = Vector2(float(oa[0]), float(oa[1]))
	var uv_sc_v: Variant = sup.get("uv_scale", [1.0, 1.0])
	var uv_sc := Vector2.ONE
	if uv_sc_v is Array and (uv_sc_v as Array).size() >= 2:
		var sa: Array = uv_sc_v as Array
		uv_sc = Vector2(float(sa[0]), float(sa[1]))
	var tint: Color = Color(str(sup.get("color", "#FFFFFF"))) if sup.has("color") else Color.WHITE
	var rep_u_override: Variant = sup.get("repetir_u", null)
	var rep_v_override: Variant = sup.get("repetir_v", null)
	var flip_v: bool = bool(sup.get("invertir_v", false))
	var mat := catalog.get_surface_material(
		mat_id, tint, uv_off, uv_sc, 0.86, 0.95, rep_u_override, rep_v_override, flip_v
	)
	var y_off: float = float(sup.get("y_offset", 0.025))
	var snap: bool = bool(sup.get("snap_to_ground", true))

	var strip_pts: Array[Vector2] = _extract_2d_array(sup.get("franja_puntos_xz", []))
	if strip_pts.is_empty() and chunk != null and not str(sup.get("walkway_id", "")).is_empty():
		var wk_id := str(sup["walkway_id"])
		var ped := chunk.ensure_pedestrian_surfaces_loaded()
		var wks_by_id: Dictionary = ped.get("walkways_by_id", {})
		var wk_v: Variant = wks_by_id.get(wk_id, {})
		if wk_v is Dictionary:
			var raw_pts: Variant = (wk_v as Dictionary).get("points_world_xz", [])
			if raw_pts is Array:
				for pt in (raw_pts as Array):
					if pt is Vector2:
						strip_pts.append(pt as Vector2)

	if strip_pts.size() >= 2:
		var ancho: float = maxf(float(sup.get("ancho_m", 1.8)), 0.3)
		var tile_m := catalog.get_material_tile_m(mat_id)
		var spec := catalog.get_material_spec(mat_id)
		var is_single_v: bool = not bool(rep_v_override if rep_v_override != null else spec.get("repeat_v", true))
		var v_span: float = tile_m.y if is_single_v else ancho
		var mesh := _build_ribbon_mesh(strip_pts, ancho, v_span, y_off, snap, sampler, mat)
		if mesh != null:
			out_meshes.append(mesh)
			var p0: Vector2 = strip_pts[0]
			out_placed.append({
				"layer": "superficies",
				"id": str(sup.get("id", mat_id)),
				"material": mat_id,
				"zone": str(sup.get("_zone", "")),
				"pos": Vector3(p0.x, float(sampler.call(p0.x, p0.y)) + y_off, p0.y),
			})
		return

	var poly_pts: Array[Vector2] = _extract_2d_array(sup.get("poligono_xz", []))
	if poly_pts.is_empty() and chunk != null and not str(sup.get("surface_id", "")).is_empty():
		var sid := str(sup["surface_id"])
		var ped2 := chunk.ensure_pedestrian_surfaces_loaded()
		var areas_by_id: Dictionary = ped2.get("areas_by_id", {})
		var pl_v: Variant = areas_by_id.get(sid, {})
		if pl_v is Dictionary:
			var raw_ring: Variant = (pl_v as Dictionary).get("outer_ring_world_xz", [])
			if raw_ring is Array:
				for rp in (raw_ring as Array):
					if rp is Vector2:
						poly_pts.append(rp as Vector2)

	if poly_pts.size() >= 3:
		var uv_rot: float = float(sup.get("uv_rot_deg", 0.0))
		var mesh_p := _build_polygon_mesh(poly_pts, uv_rot, y_off, snap, sampler, mat)
		if mesh_p != null:
			out_meshes.append(mesh_p)
			var cp: Vector2 = _poly_centroid_v2(poly_pts)
			out_placed.append({
				"layer": "superficies",
				"id": str(sup.get("id", sup.get("surface_id", mat_id))),
				"material": mat_id,
				"zone": str(sup.get("_zone", "")),
				"pos": Vector3(cp.x, float(sampler.call(cp.x, cp.y)) + y_off, cp.y),
			})


func _build_area(
	area: Dictionary,
	chunk: WorldChunk,
	catalog: AssetCatalog,
	sampler: Callable,
	out_instances: Dictionary,
	out_placed: Array
) -> void:
	var poly_pts: Array[Vector2] = _extract_2d_array(area.get("poligono_xz", []))
	if poly_pts.size() < 3:
		return
	var asset_pool_v: Variant = area.get("assets", [])
	if not (asset_pool_v is Array) or (asset_pool_v as Array).is_empty():
		return
	var asset_pool: Array = asset_pool_v as Array

	var min_p: Vector2 = poly_pts[0]
	var max_p: Vector2 = poly_pts[0]
	var area2: float = 0.0
	for i in range(poly_pts.size()):
		var p0: Vector2 = poly_pts[i]
		var p1: Vector2 = poly_pts[(i + 1) % poly_pts.size()]
		min_p = Vector2(minf(min_p.x, p0.x), minf(min_p.y, p0.y))
		max_p = Vector2(maxf(max_p.x, p0.x), maxf(max_p.y, p0.y))
		area2 += p0.x * p1.y - p1.x * p0.y
	var area_m2: float = absf(area2) * 0.5
	if area_m2 < 1.0:
		return

	var packed_poly := PackedVector2Array(poly_pts)
	var density: float = float(area.get("densidad_por_100m2", 3.0))
	var target_cnt: int = clampi(int(round(area_m2 * 0.01 * density)), 1, 700)
	var avoid_roads: bool = bool(area.get("evitar_calzadas", true))
	var avoid_bldgs: bool = bool(area.get("evitar_edificios", true))
	var sc_range_v: Variant = area.get("escala_rango", [0.85, 1.15])
	var sc_min: float = 0.85
	var sc_max: float = 1.15
	if sc_range_v is Array:
		var sc_range: Array = sc_range_v as Array
		if sc_range.size() >= 1:
			sc_min = float(sc_range[0])
		if sc_range.size() >= 2:
			sc_max = float(sc_range[1])

	var rng := RandomNumberGenerator.new()
	rng.seed = int(area.get("semilla", 1337))
	var placed: int = 0
	var attempts: int = 0
	var max_attempts: int = target_cnt * 10
	while placed < target_cnt and attempts < max_attempts:
		attempts += 1
		var wx: float = rng.randf_range(min_p.x, max_p.x)
		var wz: float = rng.randf_range(min_p.y, max_p.y)
		if not Geometry2D.is_point_in_polygon(Vector2(wx, wz), packed_poly):
			continue
		if chunk != null and avoid_roads and chunk.is_point_on_road_world(wx, wz, 0.8):
			continue
		if chunk != null and avoid_bldgs and chunk.is_point_in_building_world(wx, wz):
			continue
		var wy: float = float(sampler.call(wx, wz))
		if wy < 0.25:
			continue
		var model_id: String = str(asset_pool[rng.randi_range(0, asset_pool.size() - 1)])
		if not catalog.has_model(model_id):
			continue
		var yaw: float = rng.randf_range(0.0, TAU)
		var sc: float = rng.randf_range(sc_min, sc_max)
		var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc)), Vector3(wx, wy, wz))
		_add_instance(out_instances, model_id, xf)
		placed += 1

	var cp: Vector2 = _poly_centroid_v2(poly_pts)
	out_placed.append({
		"layer": "areas",
		"id": str(area.get("id", "area")),
		"count": placed,
		"zone": str(area.get("_zone", "")),
		"pos": Vector3(cp.x, float(sampler.call(cp.x, cp.y)), cp.y),
	})


func _build_ribbon_mesh(
	pts: Array[Vector2],
	ancho: float,
	v_span: float,
	y_off: float,
	snap: bool,
	sampler: Callable,
	mat: Material
) -> ArrayMesh:
	var sub_pts: Array[Vector2] = _subdivide_polyline(pts, 3.2)
	if sub_pts.size() < 2:
		return null

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cum_u: float = 0.0
	var prev_l := Vector3.ZERO
	var prev_r := Vector3.ZERO

	for i in range(sub_pts.size()):
		var p: Vector2 = sub_pts[i]
		var tang: Vector2
		if i == 0:
			tang = (sub_pts[1] - sub_pts[0]).normalized()
		elif i == sub_pts.size() - 1:
			tang = (sub_pts[i] - sub_pts[i - 1]).normalized()
		else:
			tang = ((sub_pts[i] - sub_pts[i - 1]).normalized() + (sub_pts[i + 1] - sub_pts[i]).normalized()).normalized()
			if tang.length_squared() < 0.01:
				tang = (sub_pts[i + 1] - sub_pts[i - 1]).normalized()
		var left2 := Vector2(tang.y, -tang.x)
		var l2: Vector2 = p + left2 * (0.5 * ancho)
		var r2: Vector2 = p - left2 * (0.5 * ancho)
		var yl: float = (float(sampler.call(l2.x, l2.y)) if snap else 0.0) + y_off
		var yr: float = (float(sampler.call(r2.x, r2.y)) if snap else 0.0) + y_off
		var cur_l := Vector3(l2.x, yl, l2.y)
		var cur_r := Vector3(r2.x, yr, r2.y)

		if i > 0:
			var seg_d: float = p.distance_to(sub_pts[i - 1])
			var next_u: float = cum_u + seg_d
			_emit_upward_tri(st, prev_l, Vector2(cum_u, 0.0), prev_r, Vector2(cum_u, v_span), cur_r, Vector2(next_u, v_span))
			_emit_upward_tri(st, prev_l, Vector2(cum_u, 0.0), cur_r, Vector2(next_u, v_span), cur_l, Vector2(next_u, 0.0))
			cum_u = next_u

		prev_l = cur_l
		prev_r = cur_r

	st.generate_tangents()
	var mesh := st.commit()
	if mat != null and mesh.get_surface_count() > 0:
		mesh.surface_set_material(0, mat)
	return mesh


func _build_polygon_mesh(
	poly_pts: Array[Vector2],
	uv_rot_deg: float,
	y_off: float,
	snap: bool,
	sampler: Callable,
	mat: Material
) -> ArrayMesh:
	var p2 := PackedVector2Array(poly_pts)
	var tris: PackedInt32Array = Geometry2D.triangulate_polygon(p2)
	if tris.is_empty():
		return null

	var origin: Vector2 = _poly_centroid_v2(poly_pts)
	var rot_rad: float = -deg_to_rad(uv_rot_deg)
	var verts3: Array[Vector3] = []
	var uvs: Array[Vector2] = []
	verts3.resize(p2.size())
	uvs.resize(p2.size())
	for i in range(p2.size()):
		var pt: Vector2 = p2[i]
		var wy: float = (float(sampler.call(pt.x, pt.y)) if snap else 0.0) + y_off
		verts3[i] = Vector3(pt.x, wy, pt.y)
		uvs[i] = (pt - origin).rotated(rot_rad)

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tri_cnt: int = int(tris.size() / 3)
	for t in range(tri_cnt):
		var i0: int = tris[t * 3]
		var i1: int = tris[t * 3 + 1]
		var i2: int = tris[t * 3 + 2]
		_emit_upward_tri(st, verts3[i0], uvs[i0], verts3[i1], uvs[i1], verts3[i2], uvs[i2])

	st.generate_tangents()
	var mesh := st.commit()
	if mat != null and mesh.get_surface_count() > 0:
		mesh.surface_set_material(0, mat)
	return mesh


func _emit_upward_tri(
	st: SurfaceTool,
	a: Vector3, ua: Vector2,
	b: Vector3, ub: Vector2,
	c: Vector3, uc: Vector2
) -> void:
	var det2d: float = (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x)
	var p0: Vector3 = a
	var u0: Vector2 = ua
	var p1: Vector3 = b
	var u1: Vector2 = ub
	var p2: Vector3 = c
	var u2: Vector2 = uc
	if det2d < 0.0:
		p1 = c
		u1 = uc
		p2 = b
		u2 = ub
	st.set_normal(Vector3.UP)
	st.set_uv(u0)
	st.add_vertex(p0)
	st.set_normal(Vector3.UP)
	st.set_uv(u1)
	st.add_vertex(p1)
	st.set_normal(Vector3.UP)
	st.set_uv(u2)
	st.add_vertex(p2)


func _decompose_railing_spans(total_len: float, double_m: float, single_m: float) -> Array:
	var out: Array = []
	var rem: float = total_len
	while rem > double_m + 2.0:
		out.append({"kind": "double", "length": double_m})
		rem -= double_m
	if rem > single_m + 1.1:
		var half: float = 0.5 * rem
		var use_d: bool = half > 0.5 * (double_m + single_m)
		out.append({"kind": "double" if use_d else "single", "length": half})
		out.append({"kind": "double" if use_d else "single", "length": half})
	elif rem >= 0.4:
		var use_d2: bool = rem > 0.5 * (double_m + single_m)
		out.append({"kind": "double" if use_d2 else "single", "length": rem})
	return out


func _place_post_dedup(
	existing: Array[Vector3],
	pos: Vector3,
	dir2: Vector2,
	out_instances: Dictionary,
	post_id: String
) -> void:
	for p in existing:
		if p.distance_squared_to(pos) <= 0.04:
			return
	existing.append(pos)
	var yaw: float = atan2(-dir2.y, dir2.x)
	var xf := Transform3D(Basis(Vector3.UP, yaw), pos)
	_add_instance(out_instances, post_id, xf)


func _sloped_railing_basis(diff_3d: Vector3, nominal_len: float, dir2: Vector2) -> Basis:
	var col_x: Vector3 = diff_3d / maxf(nominal_len, 0.1)
	var col_y: Vector3 = Vector3.UP
	var col_z := Vector3(-dir2.y, 0.0, dir2.x).normalized()
	return Basis(col_x, col_y, col_z)


func _subdivide_polyline(pts: Array[Vector2], max_seg_m: float) -> Array[Vector2]:
	var out: Array[Vector2] = []
	for i in range(pts.size()):
		var cur: Vector2 = pts[i]
		if i > 0:
			var prev: Vector2 = pts[i - 1]
			var length_m: float = cur.distance_to(prev)
			if length_m > max_seg_m:
				var steps: int = int(ceil(length_m / max_seg_m))
				for s in range(1, steps):
					out.append(prev.lerp(cur, float(s) / float(steps)))
		out.append(cur)
	return out


func _resolve_polyline_points(tramo: Dictionary, chunk: WorldChunk) -> Array[Vector2]:
	var raw: Array[Vector2] = _extract_2d_array(tramo.get("puntos_xz", []))
	if not raw.is_empty():
		return raw
	var wk := str(tramo.get("walkway_id", ""))
	if not wk.is_empty() and chunk != null:
		var ped := chunk.ensure_pedestrian_surfaces_loaded()
		var wks_by_id: Dictionary = ped.get("walkways_by_id", {})
		var wk_v: Variant = wks_by_id.get(wk, {})
		if wk_v is Dictionary:
			var out: Array[Vector2] = []
			var pts_v: Variant = (wk_v as Dictionary).get("points_world_xz", [])
			if pts_v is Array:
				for p in (pts_v as Array):
					if p is Vector2:
						out.append(p as Vector2)
			return out
	return []


func _chunk_id_for_xz(wx: float, wz: float) -> String:
	var cx: int = int(floor((wx - _grid_origin_xz.x) / _chunk_size_m))
	var cy: int = int(floor((_grid_origin_xz.y - wz) / _chunk_size_m))
	if cx < 0 or cx >= _grid_nx or cy < 0 or cy >= _grid_ny:
		return ""
	return "c_%02d_%02d" % [cx, cy]


func _scan_subzones_on_disk(zonas_base: String) -> Array[String]:
	var found: Array[String] = []
	var d_top := DirAccess.open(zonas_base)
	if d_top == null:
		return found
	d_top.list_dir_begin()
	var zona := d_top.get_next()
	while zona != "":
		if d_top.current_is_dir() and not zona.begins_with("."):
			var d_sub := DirAccess.open(zonas_base.path_join(zona))
			if d_sub != null:
				d_sub.list_dir_begin()
				var sub := d_sub.get_next()
				while sub != "":
					if d_sub.current_is_dir() and not sub.begins_with("."):
						found.append("%s/%s" % [zona, sub])
					sub = d_sub.get_next()
				d_sub.list_dir_end()
		zona = d_top.get_next()
	d_top.list_dir_end()
	found.sort()
	return found


func _read_layer_items(abs_path: String, layer_key: String) -> Array:
	var data: Variant = WorldDataLoader.load_json(abs_path)
	if data is Array:
		return data as Array
	if data is Dictionary:
		var d: Dictionary = data as Dictionary
		if d.get("items") is Array:
			return d["items"] as Array
		if d.get(layer_key) is Array:
			return d[layer_key] as Array
	return []


func _all_touched_chunk_ids() -> Dictionary:
	var s: Dictionary = {}
	for k in _objetos_by_chunk.keys():
		s[k] = true
	for k in _tramos_by_chunk.keys():
		s[k] = true
	for k in _superficies_by_chunk.keys():
		s[k] = true
	for k in _areas_by_chunk.keys():
		s[k] = true
	return s


func _push_bucket(dict: Dictionary, key: String, item: Variant) -> void:
	if not dict.has(key):
		dict[key] = []
	(dict[key] as Array).append(item)


func _add_instance(out_instances: Dictionary, model_id: String, xf: Transform3D) -> void:
	if not out_instances.has(model_id):
		out_instances[model_id] = []
	(out_instances[model_id] as Array).append(xf)


func _parse_scale(raw: Variant) -> Vector3:
	if raw is float or raw is int:
		var v: float = maxf(float(raw), 0.05)
		return Vector3(v, v, v)
	if raw is Array and (raw as Array).size() >= 3:
		var a: Array = raw as Array
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	return Vector3.ONE


func _extract_2d_array(raw: Variant) -> Array[Vector2]:
	var out: Array[Vector2] = []
	if not (raw is Array):
		return out
	for pt in (raw as Array):
		if pt is Array and (pt as Array).size() >= 2:
			var pa: Array = pt as Array
			out.append(Vector2(float(pa[0]), float(pa[1])))
		elif pt is Vector2:
			out.append(pt as Vector2)
	return out


func _poly_centroid_v2(pts: Array[Vector2]) -> Vector2:
	var s := Vector2.ZERO
	for p in pts:
		s += p
	return s / float(maxi(1, pts.size()))


func _poly_centroid_arr(raw: Array) -> Vector2:
	var s := Vector2.ZERO
	var cnt: int = 0
	for pt in raw:
		if pt is Array and (pt as Array).size() >= 2:
			var pa: Array = pt as Array
			s += Vector2(float(pa[0]), float(pa[1]))
			cnt += 1
	return s / float(maxi(1, cnt))
