class_name AutoFacadeSystem
extends RefCounted

## Sistema automatico y extensible de fachadas para toda la isla.
## Lee presets de `res://config/auto_facade_styles.json` (o `assets/mapa/auto_fachadas.json`),
## descubre automaticamente texturas de fachadas y familias de vanos nuevas en `indice.json`,
## filtra medianeras ocultas en tiempo O(1) con spatial hashing y genera lotes de muros + instancias
## por chunk compatibles con `FacadeBuilder.build_facade_dressing`.

const DEFAULT_CFG_RES := "res://config/auto_facade_styles.json"
const LIVE_CFG_REL := "assets/mapa/auto_fachadas.json"
const HASH_CELL_M := 16.0
const DEFAULT_EXCLUDED_REFS: PackedStringArray = [
	"4929201VP3142H",
	"4929401VP3142H",
	"4324017VP3142C",
	"4324023VP3142C",
	"4922300VP3142D",
	"5025109VP3152E",
	"5542090VP3154D",
	"6837001VP3163F",
	"6838301VP3163H",
	"8034006VP3183C",
	"6257001VP3165E",
	"39052A03500547",
	"4627103VP3142F",
	"4627501VP3142F",
	"4825003VP3142F",
	"5228001VP3152G",
	"5227302VP3152E",
	"5528103VP3152H",
	"5528104VP3152H",
	"5127301VP3152E",
	"5028017VP3152G",
	"5028016VP3152G",
	"5027401VP3152E",
	"5227301VP3152E",
	"5009022VP2150N",
	"5037078VP3153G",
	"5126101VP3152E",
	"6327002VP3162E",
	"6327001VP3162E",
	"6226001VP3162E",
	"6427012VP3162E",
	"6828001VP3162H",
	"4827309VP3142F",
	"4827325VP3142F",
	"4827315VP3142F",
	"4827317VP3142F",
	"4827314VP3142F",
	"4827308VP3142F",
	"5127802VP3152E",
	"4826401VP3142F",
	"4925701VP3142F",
]

var enabled: bool = true
var detail_visibility_range_m: float = 260.0
var medium_detail_visibility_range_m: float = 185.0
var micro_detail_visibility_range_m: float = 110.0
var wall_visibility_range_m: float = 900.0
var min_opening_face_width_m: float = 1.55
var min_wall_face_width_m: float = 0.55
var skip_occluded_medianeras: bool = true
var occlusion_probe_dist_m: float = 0.35

var preset_count: int = 0
var discovered_materials: Array[String] = []
var discovered_windows: Array[String] = []
var discovered_toldos: Array[String] = []
var discovered_rotulos: Array[String] = []

var _presets: Array[Dictionary] = []
var _extra_presets: Array[Dictionary] = []
var _poi_rules: Dictionary = {}
var _excluded_catastro_refs: Dictionary = {}
var _auto_discover_mats: bool = true
var _auto_discover_wins: bool = true
var _extra_mat_ids: Array[String] = []
var _extra_win_fams: Array[String] = []
var _extra_window_families: Array[String] = []
var _config_source: String = DEFAULT_CFG_RES


func reload(catalog: AssetCatalog, override_cfg_path: String = "") -> void:
	_presets.clear()
	_extra_presets.clear()
	_poi_rules.clear()
	_excluded_catastro_refs.clear()
	for ex_ref in DEFAULT_EXCLUDED_REFS:
		_excluded_catastro_refs[FacadeBuilder.clean_key(ex_ref)] = true
	for ex_ref2 in WorldChunk.LANDMARK_EXCLUDED_REFS.keys():
		_excluded_catastro_refs[FacadeBuilder.clean_key(str(ex_ref2))] = true
	_extra_mat_ids.clear()
	_extra_win_fams.clear()
	_extra_window_families.clear()
	discovered_materials.clear()
	discovered_windows.clear()
	discovered_toldos.clear()
	discovered_rotulos.clear()

	enabled = true
	detail_visibility_range_m = 260.0
	medium_detail_visibility_range_m = 185.0
	micro_detail_visibility_range_m = 110.0
	wall_visibility_range_m = 900.0
	min_opening_face_width_m = 1.55
	min_wall_face_width_m = 0.55
	skip_occluded_medianeras = true
	occlusion_probe_dist_m = 0.35
	_auto_discover_mats = true
	_auto_discover_wins = true

	var chosen_path: String = DEFAULT_CFG_RES
	if not override_cfg_path.is_empty() and FileAccess.file_exists(override_cfg_path):
		chosen_path = override_cfg_path
	else:
		var live_path: String = WorldDataLoader.resolve_repo_path(LIVE_CFG_REL)
		if FileAccess.file_exists(live_path):
			chosen_path = live_path
	_config_source = chosen_path

	var raw_v: Variant = WorldDataLoader.load_json(chosen_path)
	if raw_v is Dictionary:
		var cfg: Dictionary = raw_v as Dictionary
		enabled = bool(cfg.get("enabled", true))
		detail_visibility_range_m = maxf(60.0, float(cfg.get("detail_visibility_range_m", 260.0)))
		medium_detail_visibility_range_m = clampf(float(cfg.get("medium_detail_visibility_range_m", 185.0)), 60.0, detail_visibility_range_m)
		micro_detail_visibility_range_m = clampf(float(cfg.get("micro_detail_visibility_range_m", 110.0)), 40.0, medium_detail_visibility_range_m)
		wall_visibility_range_m = maxf(detail_visibility_range_m, float(cfg.get("wall_visibility_range_m", 900.0)))
		min_opening_face_width_m = maxf(1.45, float(cfg.get("min_opening_face_width_m", 1.55)))
		min_wall_face_width_m = clampf(float(cfg.get("min_wall_face_width_m", 0.55)), 0.15, 1.5)
		skip_occluded_medianeras = bool(cfg.get("skip_occluded_medianeras", true))
		occlusion_probe_dist_m = clampf(float(cfg.get("occlusion_probe_dist_m", 0.35)), 0.15, 0.85)
		_auto_discover_mats = bool(cfg.get("auto_discover_catalog_materials", true))
		_auto_discover_wins = bool(cfg.get("auto_discover_catalog_windows", true))

		var pr_v: Variant = cfg.get("poi_rules", {})
		if pr_v is Dictionary:
			_poi_rules = pr_v as Dictionary

		var ex_v: Variant = cfg.get("exclude_catastro_refs", [])
		if ex_v is Array:
			for ex_it in (ex_v as Array):
				var exs: String = FacadeBuilder.clean_key(str(ex_it))
				if not exs.is_empty():
					_excluded_catastro_refs[exs] = true

		var em_v: Variant = cfg.get("extra_facade_materials", [])
		if em_v is Array:
			for m_it in (em_v as Array):
				var ms: String = str(m_it).strip_edges()
				if not ms.is_empty():
					_extra_mat_ids.append(ms)

		var ew_v: Variant = cfg.get("extra_window_families", [])
		if ew_v is Array:
			for w_it in (ew_v as Array):
				var ws: String = str(w_it).strip_edges().to_lower()
				if not ws.is_empty():
					_extra_win_fams.append(ws)

		var presets_v: Variant = cfg.get("presets", [])
		if presets_v is Array:
			for pv in (presets_v as Array):
				if pv is Dictionary:
					var np := _normalize_preset(pv as Dictionary)
					if not np.is_empty():
						_presets.append(np)

	if _presets.is_empty():
		_presets.append(_normalize_preset({
			"id": "cantabro_fallback",
			"weight": 10,
			"min_floors": 1,
			"max_floors": 30,
			"usages": [""],
			"material": "tex_revoco",
			"zocalo_material": "tex_piedra",
			"colors": ["#F5EEDB", "#EAE2D3"],
			"ventanas": ["m"],
			"alfeizar": true,
			"aplique": "aplique_farol",
		}))

	if catalog != null:
		_discover_catalog_additions(catalog)

	preset_count = _presets.size() + _extra_presets.size()
	print(
		"AutoFacadeSystem: %d presets (%d auto-descubiertos), %d mats, %d vanos [%s]."
		% [
			preset_count,
			_extra_presets.size(),
			discovered_materials.size(),
			discovered_windows.size(),
			_config_source,
		]
	)


func _normalize_preset(raw: Dictionary) -> Dictionary:
	var pid: String = str(raw.get("id", "")).strip_edges()
	var mat_id: String = str(raw.get("material", "")).strip_edges()
	if pid.is_empty() or mat_id.is_empty():
		return {}

	var usages_norm: PackedStringArray = PackedStringArray()
	var u_v: Variant = raw.get("usages", [""])
	if u_v is Array:
		for uv in (u_v as Array):
			usages_norm.append(str(uv).strip_edges().to_lower())
	if usages_norm.is_empty():
		usages_norm.append("")

	var colors_norm: PackedStringArray = PackedStringArray()
	var c_v: Variant = raw.get("colors", ["#FFFFFF"])
	if c_v is Array:
		for cv in (c_v as Array):
			var cs: String = str(cv).strip_edges()
			if not cs.is_empty():
				colors_norm.append(cs)
	if colors_norm.is_empty():
		colors_norm.append("#FFFFFF")

	var wins_norm: PackedStringArray = PackedStringArray()
	var w_v: Variant = raw.get("ventanas", ["m"])
	if w_v is Array:
		for wv in (w_v as Array):
			var ws: String = str(wv).strip_edges().to_lower()
			if not ws.is_empty():
				wins_norm.append(ws)
	elif w_v is String and not str(w_v).strip_edges().is_empty():
		wins_norm.append(str(w_v).strip_edges().to_lower())
	if wins_norm.is_empty():
		wins_norm.append("m")

	return {
		"id": pid,
		"weight": maxi(1, int(raw.get("weight", 10))),
		"min_floors": int(raw.get("min_floors", 1)),
		"max_floors": int(raw.get("max_floors", 40)),
		"min_year": int(raw.get("min_year", 0)),
		"max_year": int(raw.get("max_year", 9999)),
		"usages": usages_norm,
		"material": mat_id,
		"zocalo_material": str(raw.get("zocalo_material", "tex_piedra")).strip_edges(),
		"colors": colors_norm,
		"ventanas": wins_norm,
		"separacion_vanos_m": float(raw.get("separacion_vanos_m", 2.9)),
		"contraventanas": bool(raw.get("contraventanas", false)),
		"contraventanas_prob": clampf(float(raw.get("contraventanas_prob", 0.5)), 0.0, 1.0),
		"balcon": bool(raw.get("balcon", false)),
		"balcon_prob": clampf(float(raw.get("balcon_prob", 0.45)), 0.0, 1.0),
		"balcon_cada_pisos": maxi(1, int(raw.get("balcon_cada_pisos", 1))),
		"balcon_modelo": str(raw.get("balcon_modelo", "barandilla_balcon_sola")).strip_edges(),
		"galeria_prob": clampf(float(raw.get("galeria_prob", 0.25)), 0.0, 1.0),
		"imposta_prob": clampf(float(raw.get("imposta_prob", 0.35)), 0.0, 1.0),
		"alfeizar": bool(raw.get("alfeizar", true)),
		"reja_pb": bool(raw.get("reja_pb", false)),
		"macetero": bool(raw.get("macetero", false)),
		"canalon_prob": clampf(float(raw.get("canalon_prob", 0.25)), 0.0, 1.0),
		"placa_calle_prob": clampf(float(raw.get("placa_calle_prob", 0.10)), 0.0, 1.0),
		"rejilla_muro_prob": clampf(float(raw.get("rejilla_muro_prob", 0.20)), 0.0, 1.0),
		"aplique": str(raw.get("aplique", "aplique_farol")).strip_edges(),
	}


func _discover_catalog_additions(catalog: AssetCatalog) -> void:
	discovered_materials = catalog.get_facade_material_ids()
	discovered_windows = catalog.get_window_families()
	discovered_toldos = catalog.get_model_ids_by_prefix("toldo_")
	discovered_rotulos = catalog.get_model_ids_by_prefix("rotulo_")

	var preset_mats: Dictionary = {}
	for p in _presets:
		var m: String = str(p["material"])
		if not m.is_empty():
			preset_mats[m] = true

	var preset_wins: Dictionary = {}
	for p in _presets:
		var warr: PackedStringArray = p["ventanas"] as PackedStringArray
		for ws in warr:
			preset_wins[ws] = true

	if _auto_discover_mats:
		var cand_mats: Array[String] = []
		for m in discovered_materials:
			# These textures are already used by the actual GTAB wall surfaces.
			# Do not change window/trim selection when a native wall texture is added.
			if str(catalog.get_material_spec(m).get("aplicacion", "")) == "muro_nativo":
				continue
			cand_mats.append(m)
		for em in _extra_mat_ids:
			if catalog.has_material_or_texture(em) and not cand_mats.has(em):
				cand_mats.append(em)
		var fallback_zocalo: String = "tex_piedra" if catalog.has_material_or_texture("tex_piedra") else ""
		for m in cand_mats:
			if preset_mats.has(m):
				continue
			if not catalog.has_material_or_texture(m):
				continue
			var synth := _normalize_preset({
				"id": "auto_cat_" + m,
				"weight": 18,
				"min_floors": 1,
				"max_floors": 16,
				"usages": ["residencial", "vivienda", "comercial", ""],
				"material": m,
				"zocalo_material": fallback_zocalo if not fallback_zocalo.is_empty() else m,
				"colors": ["#FFFFFF", "#F4EFE6", "#E8E0D4"],
				"ventanas": ["m", "l"],
				"separacion_vanos_m": 2.9,
				"contraventanas": true,
				"contraventanas_prob": 0.35,
				"balcon": true,
				"balcon_prob": 0.5,
				"balcon_cada_pisos": 1,
				"balcon_modelo": "barandilla_balcon_sola",
				"alfeizar": true,
				"reja_pb": false,
				"macetero": false,
				"canalon_prob": 0.25,
				"placa_calle_prob": 0.1,
				"rejilla_muro_prob": 0.2,
				"aplique": "aplique_farol",
			})
			if not synth.is_empty():
				_extra_presets.append(synth)

	if _auto_discover_wins:
		for wf in discovered_windows:
			if not preset_wins.has(wf) and not _extra_window_families.has(wf):
				_extra_window_families.append(wf)
		for ewf in _extra_win_fams:
			if catalog.has_model("marco_vano_" + ewf) and not preset_wins.has(ewf) and not _extra_window_families.has(ewf):
				_extra_window_families.append(ewf)


func compute_chunk_auto_facade_data(
	b_raw: Dictionary,
	center_xz: Vector2,
	terrain_heights: PackedFloat32Array,
	catalog: AssetCatalog,
	manual_face_ids: Dictionary
) -> Dictionary:
	var empty_res := {
		"instances": {},
		"overlay_meshes": [],
		"face_count": 0,
		"skipped_medianeras": 0,
	}
	if not enabled or catalog == null or b_raw.is_empty():
		return empty_res

	var extract: Dictionary = FacadeBuilder.extract_chunk_facades(
		b_raw,
		center_xz,
		{},
		min_wall_face_width_m
	)
	var faces_list: Array = extract.get("faces_list", []) as Array
	if faces_list.is_empty():
		return empty_res

	var part_volumes: Array = extract.get("part_volumes", []) as Array
	var spatial_hash: Dictionary = _build_part_spatial_hash(part_volumes)

	# Agrupar caras visibles por edificio tras filtrar hitos singulares y medianeras ocultas
	var bldg_faces: Dictionary = {}
	var bldg_order: Array[String] = []
	var skipped_medianeras: int = 0

	for fv in faces_list:
		var face: Dictionary = fv as Dictionary
		var b_key: String = str(face["building_key"])
		if _excluded_catastro_refs.has(b_key):
			continue
		var fid: String = str(face["face_id"])
		if manual_face_ids.has(fid):
			continue

		var occ: Dictionary = _analyze_face_occlusion(face, spatial_hash)
		if bool(occ["skip"]):
			skipped_medianeras += 1
			continue

		face["_auto_min_opening_y"] = float(occ["min_opening_y"])
		face["_auto_exposed_medianera"] = bool(occ.get("exposed_medianera", false))
		if not bldg_faces.has(b_key):
			bldg_faces[b_key] = []
			bldg_order.append(b_key)
		(bldg_faces[b_key] as Array).append(face)

	if bldg_order.is_empty():
		return {
			"instances": {},
			"overlay_meshes": [],
			"face_count": 0,
			"skipped_medianeras": skipped_medianeras,
		}

	var height_sampler := Callable(AutoFacadeSystem, "_sample_heights_world").bind(terrain_heights, center_xz)
	var wall_meshes: Array = []
	var instances_by_model: Dictionary = {}
	var dressed_faces: int = 0

	for b_key in bldg_order:
		var f_arr: Array = bldg_faces[b_key] as Array
		if f_arr.is_empty():
			continue

		var max_floors: int = 1
		var year_built: int = 0
		var usage: String = ""
		var is_commercial: bool = false
		var primary_portal_fid: String = ""
		var best_portal_score: float = -1.0

		for fv in f_arr:
			var f: Dictionary = fv as Dictionary
			max_floors = maxi(max_floors, int(f["floors"]))
			if year_built <= 0:
				year_built = int(f.get("year_built", 0))
			if usage.is_empty():
				usage = str(f.get("usage", ""))
			if bool(f.get("is_commercial", false)):
				is_commercial = true

			var fw: float = float(f["width_m"])
			var f_pois: Array = f.get("pois", []) as Array
			var mw: Vector3 = f["mid_world"] as Vector3
			var g_mid: float = _sample_heights_local(mw.x - center_xz.x, mw.z - center_xz.y, terrain_heights)
			var f_base_y: float = float(f["base_y"])
			var f_top_y: float = f_base_y + float(f["height_m"])
			var min_oy: float = float(f.get("_auto_min_opening_y", -1e6))
			if f_pois.is_empty() and fw >= 3.0 and min_oy <= g_mid + 0.35 and f_top_y >= g_mid + 2.8:
				var p_score: float = fw - absf(f_base_y - g_mid) * 2.0
				if p_score > best_portal_score:
					best_portal_score = p_score
					primary_portal_fid = str(f["face_id"])

		if primary_portal_fid.is_empty():
			var fallback_w: float = -1.0
			for fv in f_arr:
				var f: Dictionary = fv as Dictionary
				var f_pois: Array = f.get("pois", []) as Array
				var fw: float = float(f["width_m"])
				if f_pois.is_empty() and fw >= min_opening_face_width_m and fw > fallback_w:
					fallback_w = fw
					primary_portal_fid = str(f["face_id"])

		var b_seed: int = FacadeBuilder.fnv1a_32(b_key)
		var style: Dictionary = _choose_building_style(b_seed, max_floors, year_built, usage, catalog)
		var mat_id: String = str(style["material"])
		var zoc_id: String = str(style["zocalo_material"])
		if zoc_id == mat_id and max_floors >= 3 and catalog.has_material_or_texture_fast("tex_piedra"):
			zoc_id = "tex_piedra"

		var colors: PackedStringArray = style["colors"] as PackedStringArray
		var wall_color: String = colors[int(posmod(b_seed >> 5, colors.size()))]
		var win_fams: PackedStringArray = style["ventanas"] as PackedStringArray
		var win_choice: String = _choose_window_family(b_seed, win_fams)
		var is_ind: bool = _is_industrial_usage(usage)
		var use_shutters: bool = (not is_ind) and bool(style["contraventanas"]) and ((float((b_seed >> 9) & 0xFF) / 255.0) < float(style["contraventanas_prob"]))
		var use_galeria: bool = (not is_ind) and max_floors >= 3 and max_floors <= 8 and (year_built <= 0 or year_built <= 1988) and ((float((b_seed >> 17) & 0xFF) / 255.0) < float(style.get("galeria_prob", 0.25)))
		var gal_mode: String = ("center" if ((b_seed >> 19) & 1) == 0 else "edges") if use_galeria else ""
		var balc_chance: float = float(style["balcon_prob"]) * (0.65 if use_galeria else 1.0)
		var use_balcony: bool = (not is_ind) and bool(style["balcon"]) and max_floors >= 2 and ((float((b_seed >> 13) & 0xFF) / 255.0) < balc_chance)
		var use_imposta: bool = (not is_ind) and max_floors >= 3 and ((float((b_seed >> 21) & 0xFF) / 255.0) < float(style.get("imposta_prob", 0.35)))
		var b_balcon_step: int = int(style["balcon_cada_pisos"])
		if use_balcony and max_floors >= 4 and b_balcon_step == 1 and ((b_seed >> 23) & 3) == 0:
			b_balcon_step = 2

		for fv in f_arr:
			var face: Dictionary = fv as Dictionary
			var fid: String = str(face["face_id"])
			var fw: float = float(face["width_m"])
			var f_seed: int = FacadeBuilder.fnv1a_32(fid)
			var f_min_oy: float = float(face.get("_auto_min_opening_y", -1e6))
			var f_exposed_med: bool = bool(face.get("_auto_exposed_medianera", false))

			var rule: Dictionary = {
				"auto_mode": true,
				"skip_wall_quads": true,
				"offset_muro_m": 0.014,
				"material": mat_id,
				"zocalo_material": zoc_id,
				"color": wall_color,
				"min_opening_y": f_min_oy,
				"is_exposed_medianera": f_exposed_med,
				"separacion_vanos_m": float(style["separacion_vanos_m"]),
				"contraventanas": use_shutters and not f_exposed_med,
				"balcon": use_balcony and not f_exposed_med,
				"balcon_cada_pisos": b_balcon_step,
				"balcon_modelo": str(style["balcon_modelo"]),
				"galeria_mode": "" if f_exposed_med else gal_mode,
				"imposta": use_imposta and not f_exposed_med,
				"ventanas_pb_si_libre": (not is_ind) and (not f_exposed_med) and max_floors <= 3,
				"alfeizar": bool(style["alfeizar"]),
				"reja_pb": bool(style["reja_pb"]) and not f_exposed_med,
				"macetero": bool(style["macetero"]) and not f_exposed_med,
				"aplique": str(style["aplique"]),
				"canalon": (not f_exposed_med) and ((float((f_seed >> 3) & 0xFF) / 255.0) < float(style["canalon_prob"])),
				"placa_calle": (not f_exposed_med) and ((float((f_seed >> 11) & 0xFF) / 255.0) < float(style["placa_calle_prob"])),
				"rejilla_muro": (not f_exposed_med) and ((float((f_seed >> 17) & 0xFF) / 255.0) < float(style["rejilla_muro_prob"])),
				"_occlusion_fn": Callable(self, "_is_bay_occluded").bind(face, spatial_hash),
			}

			if fw >= min_opening_face_width_m:
				if f_exposed_med:
					# Medianera vista: solo vanos pequenos discretos si queda suficiente altura libre
					if float(face["base_y"]) + float(face["height_m"]) - maxf(f_min_oy, float(face["base_y"])) >= 3.2:
						rule["ventanas"] = "s"
				else:
					rule["ventanas"] = win_choice
				var f_pois: Array = face.get("pois", []) as Array
				if not f_exposed_med and not f_pois.is_empty():
					rule["planta_baja"] = _build_poi_ground_rule(f_pois, f_seed, str(style["aplique"]))
				elif not f_exposed_med and fid == primary_portal_fid:
					var g_tipo: String = "porton" if is_ind else "portal"
					rule["planta_baja"] = {
						"tipo": g_tipo,
						"aplique": str(style["aplique"]),
					}
				elif not f_exposed_med and is_commercial and fw >= 6.0 and f_min_oy < -1000.0 and ((f_seed & 3) == 0):
					rule["planta_baja"] = {
						"tipo": "escaparate",
						"aplique": "aplique_moderno",
					}

			FacadeBuilder.build_facade_dressing(
				face,
				rule,
				catalog,
				height_sampler,
				wall_meshes,
				instances_by_model,
				null
			)
			dressed_faces += 1

	return {
		"instances": instances_by_model,
		"overlay_meshes": wall_meshes,
		"face_count": dressed_faces,
		"skipped_medianeras": skipped_medianeras,
	}


func build_chunk_auto_facades(
	chunk: WorldChunk,
	catalog: AssetCatalog,
	manual_face_ids: Dictionary
) -> Dictionary:
	if not enabled or chunk == null or catalog == null or chunk.building_count <= 0:
		return {
			"instances": {},
			"overlay_meshes": [],
			"face_count": 0,
			"skipped_medianeras": 0,
		}
	return compute_chunk_auto_facade_data(
		chunk.get_raw_buildings_data(),
		chunk.center_xz,
		chunk.get_terrain_heights(),
		catalog,
		manual_face_ids
	)


static func _sample_heights_local(lx: float, lz: float, terrain_heights: PackedFloat32Array) -> float:
	if terrain_heights.size() != 101 * 101:
		return 0.0
	var gx := clampf((lx + 250.0) / 5.0, 0.0, 100.0)
	var gz := clampf((lz + 250.0) / 5.0, 0.0, 100.0)
	var c0 := mini(99, int(floor(gx)))
	var r0 := mini(99, int(floor(gz)))
	var tx := gx - float(c0)
	var tz := gz - float(r0)
	var y00: float = terrain_heights[r0 * 101 + c0]
	var y10: float = terrain_heights[r0 * 101 + (c0 + 1)]
	var y01: float = terrain_heights[(r0 + 1) * 101 + c0]
	var y11: float = terrain_heights[(r0 + 1) * 101 + (c0 + 1)]
	return lerpf(lerpf(y00, y10, tx), lerpf(y01, y11, tx), tz)


static func _sample_heights_world(wx: float, wz: float, terrain_heights: PackedFloat32Array, center_xz: Vector2) -> float:
	return _sample_heights_local(wx - center_xz.x, wz - center_xz.y, terrain_heights) + 0.06


func _build_part_spatial_hash(part_volumes: Array) -> Dictionary:
	var grid: Dictionary = {}
	for pv in part_volumes:
		var vol: Dictionary = pv as Dictionary
		var min_gx: int = int(floor((float(vol["min_x"]) - 0.8) / HASH_CELL_M))
		var max_gx: int = int(floor((float(vol["max_x"]) + 0.8) / HASH_CELL_M))
		var min_gz: int = int(floor((float(vol["min_z"]) - 0.8) / HASH_CELL_M))
		var max_gz: int = int(floor((float(vol["max_z"]) + 0.8) / HASH_CELL_M))
		for gx in range(min_gx, max_gx + 1):
			for gz in range(min_gz, max_gz + 1):
				var ck := Vector2i(gx, gz)
				if not grid.has(ck):
					grid[ck] = []
				(grid[ck] as Array).append(vol)
	return grid


func _analyze_face_occlusion(face: Dictionary, spatial_hash: Dictionary) -> Dictionary:
	var a_w: Vector2 = face["a_world"] as Vector2
	var b_w: Vector2 = face["b_world"] as Vector2
	var nrm: Vector2 = face["normal_xz"] as Vector2
	var b_key: String = str(face["building_key"])
	var p_idx: int = int(face["part_index"])
	var f_base: float = float(face["base_y"])
	var f_top: float = f_base + float(face["height_m"])

	var full_hits: int = 0
	var partial_hits: int = 0
	var other_bldg_partial: int = 0
	var max_partial_top: float = -1e6

	for t in PackedFloat32Array([0.14, 0.32, 0.50, 0.68, 0.86]):
		var probe: Vector2 = a_w.lerp(b_w, t) + nrm * occlusion_probe_dist_m
		var ck := Vector2i(int(floor(probe.x / HASH_CELL_M)), int(floor(probe.y / HASH_CELL_M)))
		if not spatial_hash.has(ck):
			continue
		var cands: Array = spatial_hash[ck] as Array
		var probe_full: bool = false
		var probe_partial: bool = false
		var probe_other_bldg: bool = false
		var probe_cover_top: float = -1e6
		for cv in cands:
			var other: Dictionary = cv as Dictionary
			var ob_key: String = str(other["building_key"])
			var op_idx: int = int(other["part_index"])
			if ob_key == b_key and op_idx == p_idx:
				continue
			if probe.x < float(other["min_x"]) or probe.x > float(other["max_x"]):
				continue
			if probe.y < float(other["min_z"]) or probe.y > float(other["max_z"]):
				continue
			var o_base: float = float(other["base_y"])
			var o_top: float = float(other["top_y"])
			if o_top <= f_base + 0.25 or o_base >= f_top - 0.25:
				continue
			var poly: PackedVector2Array = other["poly"] as PackedVector2Array
			if not Geometry2D.is_point_in_polygon(probe, poly):
				continue
			if o_top > probe_cover_top:
				probe_cover_top = o_top
			if o_top >= f_top - 1.2 and o_base <= f_base + 0.9:
				probe_full = true
				break
			if o_top > f_base + 0.45:
				probe_partial = true
				if ob_key != b_key:
					probe_other_bldg = true
		if probe_full:
			full_hits += 1
			partial_hits += 1
			if probe_cover_top > max_partial_top:
				max_partial_top = probe_cover_top
		elif probe_partial:
			partial_hits += 1
			if probe_other_bldg:
				other_bldg_partial += 1
			if probe_cover_top > max_partial_top:
				max_partial_top = probe_cover_top

	if skip_occluded_medianeras and (full_hits >= 4 or (full_hits >= 3 and partial_hits >= 4)):
		return {"skip": true, "min_opening_y": f_top, "exposed_medianera": true}
	var min_opening_y: float = -1e6
	var exposed_med: bool = false
	if partial_hits >= 3 and max_partial_top > f_base + 0.45:
		min_opening_y = max_partial_top + 0.35
		if other_bldg_partial >= 3:
			exposed_med = true
	return {"skip": false, "min_opening_y": min_opening_y, "exposed_medianera": exposed_med}


func _is_bay_occluded(
	bay_world_xz: Vector2,
	axis_x: Vector3,
	axis_z: Vector3,
	half_w: float,
	y_bot: float,
	y_top: float,
	face: Dictionary,
	spatial_hash: Dictionary
) -> bool:
	var b_key: String = str(face["building_key"])
	var p_idx: int = int(face["part_index"])
	var ax2 := Vector2(axis_x.x, axis_x.z)
	var az2 := Vector2(axis_z.x, axis_z.z)
	var lateral_offsets := PackedFloat32Array([-half_w * 0.85, 0.0, half_w * 0.85])
	var depth_offsets := PackedFloat32Array([0.32, 0.85])
	for doff in depth_offsets:
		for loff in lateral_offsets:
			var probe: Vector2 = bay_world_xz + ax2 * loff + az2 * doff
			var ck := Vector2i(int(floor(probe.x / HASH_CELL_M)), int(floor(probe.y / HASH_CELL_M)))
			if not spatial_hash.has(ck):
				continue
			for cv in (spatial_hash[ck] as Array):
				var other: Dictionary = cv as Dictionary
				if str(other["building_key"]) == b_key and int(other["part_index"]) == p_idx:
					continue
				if probe.x < float(other["min_x"]) or probe.x > float(other["max_x"]):
					continue
				if probe.y < float(other["min_z"]) or probe.y > float(other["max_z"]):
					continue
				var o_base: float = float(other["base_y"])
				var o_top: float = float(other["top_y"])
				if o_top <= y_bot + 0.08 or o_base >= y_top - 0.08:
					continue
				if Geometry2D.is_point_in_polygon(probe, other["poly"] as PackedVector2Array):
					return true
	return false


func _choose_building_style(
	b_seed: int,
	floors: int,
	year_built: int,
	usage: String,
	catalog: AssetCatalog
) -> Dictionary:
	var usage_low: String = usage.strip_edges().to_lower()
	var pool: Array[Dictionary] = []
	var total_w: int = 0

	for src_v in [_presets, _extra_presets]:
		for pv in (src_v as Array):
			var p: Dictionary = pv as Dictionary
			var m_id: String = str(p["material"])
			if not catalog.has_material_or_texture_fast(m_id):
				continue
			if floors < int(p["min_floors"]) or floors > int(p["max_floors"]):
				continue
			if year_built > 0 and (year_built < int(p["min_year"]) or year_built > int(p["max_year"])):
				continue
			var usages: PackedStringArray = p["usages"] as PackedStringArray
			if not _usage_matches(usage_low, usages):
				continue
			var w: int = int(p["weight"])
			pool.append(p)
			total_w += w

	if pool.is_empty():
		for src_v in [_presets, _extra_presets]:
			for pv in (src_v as Array):
				var p: Dictionary = pv as Dictionary
				var m_id: String = str(p["material"])
				if not catalog.has_material_or_texture_fast(m_id):
					continue
				if _is_industrial_usage(usage_low) and str(p["id"]) == "industrial_nave":
					return p
				pool.append(p)
				total_w += int(p["weight"])

	if pool.is_empty():
		return _presets[0]

	var pick: int = int(posmod(b_seed, maxi(1, total_w)))
	var acc: int = 0
	for p in pool:
		acc += int(p["weight"])
		if pick < acc:
			return p
	return pool[pool.size() - 1]


func _choose_window_family(b_seed: int, style_wins: PackedStringArray) -> String:
	var candidates: Array[String] = []
	for ws in style_wins:
		candidates.append(ws)
	if not _extra_window_families.is_empty() and ((b_seed & 7) == 0):
		for ewf in _extra_window_families:
			candidates.append(ewf)
	var idx: int = int(posmod(b_seed >> 3, candidates.size()))
	return candidates[idx]


func _usage_matches(usage_low: String, usages: PackedStringArray) -> bool:
	if usages.has(""):
		return true
	if usage_low.is_empty():
		return usages.has("residencial") or usages.has("1_residential")
	for u in usages:
		if u.is_empty():
			continue
		if usage_low.contains(u):
			return true
		if usage_low.contains("1_residential") and u in ["residencial", "vivienda"]:
			return true
		if usage_low.contains("4_2_retail") and u in ["comercial"]:
			return true
		if usage_low.contains("4_1_office") and u in ["oficinas"]:
			return true
		if usage_low.contains("4_3_publicservices") and u in ["cultural", "educativo", "sanitario", "hotel"]:
			return true
		if usage_low.contains("3_industrial") and u in ["industrial", "almacen"]:
			return true
		if usage_low.contains("2_agriculture") and u in ["agrario", "rural"]:
			return true
	return false


func _is_industrial_usage(usage_low: String) -> bool:
	if usage_low.is_empty():
		return false
	return usage_low.contains("3_industrial") or usage_low.contains("2_agriculture") or usage_low.contains("industr") or usage_low.contains("almacen") or usage_low.contains("agrario") or usage_low.contains("transporte")


func _build_poi_ground_rule(f_pois: Array, f_seed: int, default_aplique: String) -> Dictionary:
	var raw_tokens: String = ""
	for pv in f_pois:
		if pv is Dictionary:
			var pd: Dictionary = pv as Dictionary
			raw_tokens += " " + str(pd.get("category", "")).to_lower() + " " + str(pd.get("name", "")).to_lower()

	var tipo: String = "tienda"
	if _has_any_keyword(raw_tokens, "bar_keywords", ["bar", "cafe", "cafeteria", "restaurante", "pub", "cerveceria", "taberna", "sidreria", "taperia", "heladeria"]):
		tipo = "bar"
	elif _has_any_keyword(raw_tokens, "garage_keywords", ["garaje", "parking", "taller", "nave", "almacen", "industrial"]):
		tipo = "porton"

	var out: Dictionary = {
		"tipo": tipo,
		"aplique": "aplique_farol" if tipo == "bar" else ("aplique_moderno" if tipo == "tienda" else default_aplique),
	}
	if tipo == "bar" or tipo == "tienda":
		if not discovered_toldos.is_empty() and ((f_seed & 1) == 0):
			out["toldo_id"] = discovered_toldos[int(posmod(f_seed >> 4, discovered_toldos.size()))]
		if not discovered_rotulos.is_empty():
			out["rotulo_id"] = discovered_rotulos[int(posmod(f_seed >> 8, discovered_rotulos.size()))]
	return out


func _has_any_keyword(haystack: String, rule_key: String, defaults: Array) -> bool:
	var kw_v: Variant = _poi_rules.get(rule_key, defaults)
	var kws: Array = (kw_v as Array) if (kw_v is Array) else defaults
	for kw_it in kws:
		var ks: String = str(kw_it).to_lower()
		if not ks.is_empty() and haystack.contains(ks):
			return true
	return false
