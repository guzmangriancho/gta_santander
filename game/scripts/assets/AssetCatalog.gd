class_name AssetCatalog
extends RefCounted

## Cargador y cache central de `assets/biblioteca/catalogo/indice.json`.
## Resuelve `res://assets_runtime/` (sincronizado con sync_game_assets.py) con respaldo
## al repositorio raiz, leyendo GLB/PNG desde buffers para funcionar en editor y export.

const CATALOG_INDEX_REL := "assets/biblioteca/catalogo/indice.json"
const MODULES := preload("res://scripts/assets/AutoFacadeModules.gd")

const SURFACE_SHADER_SRC := """
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 tile_size_m = vec2(2.0, 2.0);
uniform vec2 uv_offset = vec2(0.0, 0.0);
uniform vec2 uv_scale_mult = vec2(1.0, 1.0);
uniform vec4 tint_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float roughness_val : hint_range(0.05, 1.0) = 0.86;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.95;
uniform bool repeat_u = true;
uniform bool repeat_v = true;
uniform bool flip_v = false;
uniform bool use_vertex_color = false;

void fragment() {
	// UV en metros; tile_size_m viene en metros desde materiales/.
	vec2 scaled = (UV / max(tile_size_m, vec2(0.01))) * uv_scale_mult + uv_offset;
	if (!repeat_u) {
		scaled.x = clamp(scaled.x, 0.004, 0.996);
	}
	if (!repeat_v) {
		scaled.y = clamp(scaled.y, 0.004, 0.996);
	}
	if (flip_v) {
		scaled.y = 1.0 - scaled.y;
	}
	// Normales OpenGL +Y nativas de Godot (nunca invertir el canal verde).
	vec3 alb = texture(albedo_tex, scaled).rgb * tint_color.rgb;
	if (use_vertex_color) {
		alb *= COLOR.rgb;
	}
	vec3 nrm = texture(normal_tex, scaled).rgb;
	ALBEDO = alb;
	NORMAL_MAP = nrm;
	NORMAL_MAP_DEPTH = normal_strength;
	ROUGHNESS = roughness_val;
	METALLIC = 0.0;
}
"""

# Set before loading; applies only to image pairs managed by this catalog.
var texture_max_size: int = 0

var _sidewalk_material: StandardMaterial3D
var _initialized := false
var _model_paths: Dictionary = {}
var _texture_dirs: Dictionary = {}
var _material_paths: Dictionary = {}
var _conjunto_glb_paths: Dictionary = {}
var _catalog_paths: Dictionary = {}
var _material_specs: Dictionary = {}
var _piece_meta: Dictionary = {}
var _railing_dims: Vector2 = Vector2(6.72, 4.48)

var _mesh_cache: Dictionary = {}
var _facade_mesh_cache: Dictionary = {}
var _mesh_aabb_cache: Dictionary = {}
var _tex_cache: Dictionary = {}
var _texture_meta: Dictionary = {}
var _surface_mat_cache: Dictionary = {}
var _surface_shader: Shader


static func resolve_asset_path(rel_path: String) -> String:
	var clean := rel_path.replace("\\", "/").lstrip("/")
	# Editor always uses current tracked assets, never a stale staging tree.
	if clean.begins_with("assets/") and not OS.has_feature("editor"):
		var staged := "res://assets_runtime/" + clean.substr(7)
		if FileAccess.file_exists(staged) or DirAccess.dir_exists_absolute(staged):
			return staged
	return WorldDataLoader.resolve_repo_path(clean)


func reload() -> bool:
	_initialized = false
	_model_paths.clear()
	_texture_dirs.clear()
	_material_paths.clear()
	_conjunto_glb_paths.clear()
	_catalog_paths.clear()
	_material_specs.clear()
	_piece_meta.clear()
	_mesh_cache.clear()
	_facade_mesh_cache.clear()
	_mesh_aabb_cache.clear()
	_tex_cache.clear()
	_texture_meta.clear()
	_surface_mat_cache.clear()
	_railing_dims = Vector2(6.72, 4.48)
	return ensure_loaded()


func ensure_loaded() -> bool:
	if _initialized:
		return true
	_initialized = true
	_surface_shader = Shader.new()
	_surface_shader.code = SURFACE_SHADER_SRC

	var idx_path := resolve_asset_path(CATALOG_INDEX_REL)
	var data: Variant = WorldDataLoader.load_json(idx_path)
	if not (data is Dictionary):
		push_warning("AssetCatalog: no se pudo leer %s" % idx_path)
		return false

	var data_dict: Dictionary = data as Dictionary
	var cat_raw: Variant = data_dict.get("catalogos", {})
	if cat_raw is Dictionary:
		_catalog_paths = cat_raw as Dictionary
	var rec_raw: Variant = data_dict.get("recursos", {})
	if rec_raw is Dictionary:
		var rec: Dictionary = rec_raw as Dictionary
		if rec.get("modelos") is Dictionary:
			_model_paths = rec["modelos"] as Dictionary
		if rec.get("texturas") is Dictionary:
			_texture_dirs = rec["texturas"] as Dictionary
		if rec.get("materiales") is Dictionary:
			_material_paths = rec["materiales"] as Dictionary
		if rec.get("conjuntos") is Dictionary:
			_conjunto_glb_paths = rec["conjuntos"] as Dictionary

	_load_material_specs()
	_load_piece_metadata()
	_load_railing_catalog()
	MODULES.register_into_catalog(_mesh_cache, _mesh_aabb_cache, _piece_meta, _model_paths)
	print(
		"AssetCatalog: %d modelos, %d texturas, %d materiales, %d conjuntos ref (%s)."
		% [_model_paths.size(), _texture_dirs.size(), _material_specs.size(), _conjunto_glb_paths.size(), idx_path]
	)
	return true


func has_model(model_id: String) -> bool:
	ensure_loaded()
	return _model_paths.has(model_id)


func has_model_fast(model_id: String) -> bool:
	return _model_paths.has(model_id)


func is_reference_only_conjunto(conjunto_id: String) -> bool:
	ensure_loaded()
	return _conjunto_glb_paths.has(conjunto_id)


func has_material_or_texture(mat_id: String) -> bool:
	ensure_loaded()
	return _material_specs.has(mat_id) or _texture_dirs.has(mat_id)


func has_material_or_texture_fast(mat_id: String) -> bool:
	return _material_specs.has(mat_id) or _texture_dirs.has(mat_id)


func get_piece_meta(piece_id: String) -> Dictionary:
	ensure_loaded()
	var meta_v: Variant = _piece_meta.get(piece_id, {})
	return (meta_v as Dictionary) if (meta_v is Dictionary) else {}


func get_piece_meta_fast(piece_id: String) -> Dictionary:
	var meta_v: Variant = _piece_meta.get(piece_id, {})
	return (meta_v as Dictionary) if (meta_v is Dictionary) else {}


func get_piece_size(piece_id: String) -> Vector3:
	var meta := get_piece_meta(piece_id)
	if meta.has("size"):
		return meta["size"] as Vector3
	return Vector3(1.0, 1.0, 1.0)


func get_piece_size_fast(piece_id: String) -> Vector3:
	var meta := get_piece_meta_fast(piece_id)
	if meta.has("size"):
		return meta["size"] as Vector3
	return Vector3(1.0, 1.0, 1.0)


# Facade cells own their mesh while visible. A weak cache shares it between
# active cells without pinning every window variant after the cells unload.
func get_facade_model_mesh(model_id: String) -> ArrayMesh:
	var cached: WeakRef = _facade_mesh_cache.get(model_id)
	if cached != null:
		var live := cached.get_ref() as ArrayMesh
		if live != null:
			return live
	var mesh := get_model_mesh(model_id, false)
	if mesh != null:
		_facade_mesh_cache[model_id] = weakref(mesh)
	return mesh


func get_material_spec(mat_id: String) -> Dictionary:
	ensure_loaded()
	var sp: Variant = _material_specs.get(mat_id, {})
	return (sp as Dictionary) if (sp is Dictionary) else {}


func get_material_tile_m(mat_id: String) -> Vector2:
	var sp := get_material_spec(mat_id)
	if sp.has("tile_m"):
		return sp["tile_m"] as Vector2
	return Vector2(2.0, 2.0)


func get_texture_dimensions(mat_or_tex_id: String) -> Vector2i:
	get_texture_pair(mat_or_tex_id)
	var tm: Variant = _texture_meta.get(mat_or_tex_id, {})
	if tm is Dictionary:
		var d: Dictionary = tm as Dictionary
		if d.has("albedo_size_px"):
			return d["albedo_size_px"] as Vector2i
	return Vector2i.ZERO


func get_all_model_ids() -> Array:
	ensure_loaded()
	return _model_paths.keys()


func get_facade_material_ids() -> Array[String]:
	ensure_loaded()
	var out: Array[String] = []
	var seen: Dictionary = {}
	for k_v in _texture_dirs.keys():
		var k: String = str(k_v)
		var dir_s: String = str(_texture_dirs[k_v]).to_lower()
		if dir_s.contains("/fachadas/") or dir_s.contains("fachada"):
			if not seen.has(k):
				seen[k] = true
				out.append(k)
	for k_v in _material_specs.keys():
		var k: String = str(k_v)
		if seen.has(k):
			continue
		var sp_v: Variant = _material_specs[k_v]
		if sp_v is Dictionary:
			var ap: String = str((sp_v as Dictionary).get("albedo_path", "")).to_lower()
			if ap.contains("/fachadas/") or ap.contains("fachada"):
				seen[k] = true
				out.append(k)
	out.sort()
	return out


func get_window_families() -> Array[String]:
	ensure_loaded()
	var out: Array[String] = []
	for k_v in _model_paths.keys():
		var k: String = str(k_v)
		if k.begins_with("marco_vano_"):
			var suf: String = k.substr(11)
			if not suf.is_empty() and has_model("vidrio_vano_" + suf):
				out.append(suf)
	out.sort()
	return out


func get_model_ids_by_prefix(prefix: String) -> Array[String]:
	ensure_loaded()
	var out: Array[String] = []
	for k_v in _model_paths.keys():
		var k: String = str(k_v)
		if k.begins_with(prefix):
			out.append(k)
	out.sort()
	return out


func resolve_conjunto_spec(conjunto_id: String) -> Dictionary:
	ensure_loaded()
	# Los GLB bajo conjuntos/ (ej. camello_barandilla_ejemplo_dos_vanos) son solo referencia visual.
	if is_reference_only_conjunto(conjunto_id):
		push_warning("AssetCatalog: '%s' es un GLB de referencia visual; usa el conjunto modular 'barandilla_el_camello'." % conjunto_id)
		return {}

	if conjunto_id in ["barandilla_el_camello", "camello_barandilla", "barandilla_dos_tramos"]:
		return {
			"type": "segmented_railing",
			"post_id": "camello_barandilla_poste",
			"span_double_id": "camello_barandilla_vano_doble",
			"span_single_id": "camello_barandilla_vano_simple",
			"pretil_id": "camello_barandilla_pretil_opcional",
			"double_m": _railing_dims.x,
			"single_m": _railing_dims.y,
		}
	if conjunto_id in ["baranda_piquio", "baranda_mar_azul_corta", "baranda_inox_corta", "baranda_muelle_dos_tubos", "baranda_tecnica_corta"]:
		var sz := get_piece_size(conjunto_id)
		return {
			"type": "uniform_span",
			"segment_id": conjunto_id,
			"step_m": maxf(sz.x, 0.8),
		}
	if has_model(conjunto_id):
		var sz2 := get_piece_size(conjunto_id)
		return {
			"type": "uniform_repeat",
			"segment_id": conjunto_id,
			"step_m": clampf(maxf(sz2.x, 1.5), 1.2, 6.0),
		}
	return {}


func get_model_aabb(model_id: String) -> AABB:
	if _mesh_aabb_cache.has(model_id):
		return _mesh_aabb_cache[model_id] as AABB
	var m: ArrayMesh = get_model_mesh(model_id)
	if m != null:
		return m.get_aabb()
	return AABB(Vector3.ZERO, Vector3.ONE)


func get_model_mesh(model_id: String, keep_cached: bool = true) -> ArrayMesh:
	ensure_loaded()
	if _mesh_cache.has(model_id):
		return _mesh_cache[model_id] as ArrayMesh

	var rel_path := ""
	if _model_paths.has(model_id):
		rel_path = str(_model_paths[model_id])
	elif _conjunto_glb_paths.has(model_id):
		rel_path = str(_conjunto_glb_paths[model_id])
	else:
		push_warning("AssetCatalog: modelo desconocido '%s'" % model_id)
		return null

	var resolved := resolve_asset_path(rel_path)
	if not FileAccess.file_exists(resolved):
		push_warning("AssetCatalog: no existe GLB '%s'" % resolved)
		return null

	var bytes := FileAccess.get_file_as_bytes(resolved)
	if bytes.is_empty():
		push_warning("AssetCatalog: GLB vacio '%s'" % resolved)
		return null

	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_buffer(bytes, resolved.get_base_dir(), state)
	if err != OK:
		push_warning("AssetCatalog: error parseando buffer GLB '%s' (%d)" % [resolved, err])
		return null

	var generated: Node = doc.generate_scene(state)
	if generated == null:
		push_warning("AssetCatalog: generate_scene null en '%s'" % resolved)
		return null

	var collected: Array[Dictionary] = []
	_collect_surface_specs_recursive(generated, Transform3D.IDENTITY, collected)
	generated.free()

	if collected.is_empty():
		push_warning("AssetCatalog: sin superficies en '%s'" % resolved)
		return null

	# Keep authored levels and furnishings, but use one material for the
	# sidewalk and the two authored additions that continue its surface.
	if model_id in ["mortera_plaza_condes", "pereda_empalme_acera"]:
		var tile := get_sidewalk_material()
		if tile.albedo_texture != null:
			for spec: Dictionary in collected:
				var source := spec.get("mat") as StandardMaterial3D
				if model_id == "pereda_empalme_acera" or (source != null and source.albedo_texture != null):
					spec["mat"] = tile


	# The quay surface continues the same sidewalk granite. Keep every stone
	# wall and coping material, changing only the named walkable top.
	if model_id == "muelle_calderon" or model_id.begins_with("pereda_cantil_c_"):
		var tile := get_sidewalk_material()
		if tile.albedo_texture != null:
			for spec: Dictionary in collected:
				var source := spec.get("mat") as StandardMaterial3D
				if source != null and source.resource_name == "mc_pavimento":
					spec["mat"] = tile


	var finalized := _merge_surface_specs(collected)
	if finalized.is_empty():
		push_warning("AssetCatalog: sin superficies validas tras merge en '%s'" % resolved)
		return null

	var total_tris := 0
	var imp := ImporterMesh.new()
	var empty_bs: Array[Array] = []
	var empty_lods: Dictionary = {}
	for s_idx in range(finalized.size()):
		var fspec: Dictionary = finalized[s_idx] as Dictionary
		var prim: int = int(fspec["prim"])
		var s_arr: Array = fspec["arrays"] as Array
		var s_mat: Material = fspec["mat"] as Material
		if prim == Mesh.PRIMITIVE_TRIANGLES:
			if s_arr[Mesh.ARRAY_INDEX] is PackedInt32Array:
				total_tris += int((s_arr[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3)
			elif s_arr[Mesh.ARRAY_VERTEX] is PackedVector3Array:
				total_tris += int((s_arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3)
		imp.add_surface(prim as Mesh.PrimitiveType, s_arr, empty_bs, empty_lods, s_mat, "%s_s%d" % [model_id, s_idx])

	if total_tris >= 120 and imp.has_method("generate_lods"):
		imp.generate_lods(deg_to_rad(60.0), deg_to_rad(25.0), [])

	var baked: ArrayMesh = imp.get_mesh()
	if baked == null or baked.get_surface_count() == 0:
		baked = ArrayMesh.new()
		for fspec_v in finalized:
			var fspec2: Dictionary = fspec_v as Dictionary
			var ds := baked.get_surface_count()
			baked.add_surface_from_arrays(int(fspec2["prim"]) as Mesh.PrimitiveType, fspec2["arrays"] as Array)
			var fm: Material = fspec2["mat"] as Material
			if fm != null:
				baked.surface_set_material(ds, fm)

	if baked.get_surface_count() == 0:
		push_warning("AssetCatalog: sin superficies en '%s'" % resolved)
		return null

	if keep_cached:
		_mesh_cache[model_id] = baked
		_mesh_aabb_cache[model_id] = baked.get_aabb()
	return baked


func get_sidewalk_material() -> StandardMaterial3D:
	if _sidewalk_material == null:
		_sidewalk_material = make_ground_material("tex_baldosa", 0.88, Color(0.74, 0.71, 0.67))
		_sidewalk_material.resource_name = "baldosa_acera"
	return _sidewalk_material


func make_ground_material(id: String, rough: float, tint: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.roughness = rough
	mat.albedo_texture = get_texture_pair(id).get("albedo") as Texture2D
	if mat.albedo_texture == null:
		mat.vertex_color_use_as_albedo = true
		return mat
	mat.albedo_color = tint
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.uv1_triplanar = true
	mat.uv1_world_triplanar = true
	var tile := get_material_tile_m(id)
	mat.uv1_scale = Vector3(1.0 / tile.x, 1.0 / tile.y, 1.0 / tile.y)
	return mat


func get_texture_pair(mat_or_tex_id: String) -> Dictionary:
	ensure_loaded()
	if _tex_cache.has(mat_or_tex_id):
		return _tex_cache[mat_or_tex_id] as Dictionary

	var alb_rel := ""
	var nrm_rel := ""
	if _material_specs.has(mat_or_tex_id):
		var sp: Dictionary = _material_specs[mat_or_tex_id] as Dictionary
		alb_rel = str(sp.get("albedo_path", ""))
		nrm_rel = str(sp.get("normal_path", ""))

	if (alb_rel.is_empty() or nrm_rel.is_empty()) and _texture_dirs.has(mat_or_tex_id):
		var found := _find_textures_in_dir(str(_texture_dirs[mat_or_tex_id]))
		if alb_rel.is_empty():
			alb_rel = str(found.get("albedo", ""))
		if nrm_rel.is_empty():
			nrm_rel = str(found.get("normal", ""))

	var alb_res := _load_image_texture(alb_rel)
	var nrm_res := _load_image_texture(nrm_rel)
	var pair := {
		"albedo": alb_res.get("texture"),
		"normal": nrm_res.get("texture"),
	}
	_texture_meta[mat_or_tex_id] = {
		"albedo_size_px": alb_res.get("size_px", Vector2i.ZERO),
		"normal_size_px": nrm_res.get("size_px", Vector2i.ZERO),
		"albedo_path": alb_rel,
		"normal_path": nrm_rel,
	}
	_tex_cache[mat_or_tex_id] = pair
	return pair


func get_surface_material(
	mat_id: String,
	tint: Color = Color.WHITE,
	uv_offset: Vector2 = Vector2.ZERO,
	uv_scale_mult: Vector2 = Vector2.ONE,
	roughness_val: float = 0.86,
	normal_strength: float = 0.95,
	repeat_u_override: Variant = null,
	repeat_v_override: Variant = null,
	flip_v: bool = false,
	use_vertex_color: bool = false
) -> ShaderMaterial:
	ensure_loaded()
	var spec := get_material_spec(mat_id)
	var default_rep_u := bool(spec.get("repeat_u", true))
	var default_rep_v := bool(spec.get("repeat_v", true))
	var rep_u := bool(repeat_u_override) if repeat_u_override != null else default_rep_u
	var rep_v := bool(repeat_v_override) if repeat_v_override != null else default_rep_v

	var cache_key := "%s|%s|%.3f,%.3f|%.3f,%.3f|%.2f|%.2f|%s%s%s%s" % [
		mat_id, tint.to_html(false), uv_offset.x, uv_offset.y,
		uv_scale_mult.x, uv_scale_mult.y, roughness_val, normal_strength,
		"1" if rep_u else "0",
		"1" if rep_v else "0",
		"1" if flip_v else "0",
		"1" if use_vertex_color else "0",
	]
	if _surface_mat_cache.has(cache_key):
		return _surface_mat_cache[cache_key] as ShaderMaterial

	var mat := ShaderMaterial.new()
	mat.shader = _surface_shader
	var pair := get_texture_pair(mat_id)
	if pair.get("albedo") != null:
		mat.set_shader_parameter("albedo_tex", pair["albedo"])
	if pair.get("normal") != null:
		mat.set_shader_parameter("normal_tex", pair["normal"])

	var tile_m := get_material_tile_m(mat_id)
	mat.set_shader_parameter("tile_size_m", tile_m)
	mat.set_shader_parameter("uv_offset", uv_offset)
	mat.set_shader_parameter("uv_scale_mult", uv_scale_mult)
	mat.set_shader_parameter("tint_color", tint)
	mat.set_shader_parameter("roughness_val", roughness_val)
	mat.set_shader_parameter("normal_strength", normal_strength)
	mat.set_shader_parameter("repeat_u", rep_u)
	mat.set_shader_parameter("repeat_v", rep_v)
	mat.set_shader_parameter("flip_v", flip_v)
	mat.set_shader_parameter("use_vertex_color", use_vertex_color)

	_surface_mat_cache[cache_key] = mat
	return mat


func _load_material_specs() -> void:
	var seen_files: Dictionary = {}
	for mat_id in _material_paths.keys():
		var rel := str(_material_paths[mat_id])
		if seen_files.has(rel):
			continue
		seen_files[rel] = true
		var parsed: Variant = WorldDataLoader.load_json(resolve_asset_path(rel))
		if parsed is Array:
			for item in (parsed as Array):
				if item is Dictionary and (item as Dictionary).has("id"):
					_register_material_entry(item as Dictionary)
		elif parsed is Dictionary and (parsed as Dictionary).has("id"):
			_register_material_entry(parsed as Dictionary)

	var cenefa_rel := str(_catalog_paths.get("cenefa_el_camello", "assets/biblioteca/local/sardinero/el_camello/catalogo_cenefa.json"))
	var cenefa_data: Variant = WorldDataLoader.load_json(resolve_asset_path(cenefa_rel))
	var modulo := Vector2(7.2, 1.8)
	if cenefa_data is Dictionary:
		var cdict: Dictionary = cenefa_data as Dictionary
		var mod_v: Variant = cdict.get("modulo_m_estimado", [7.2, 1.8])
		if mod_v is Array and (mod_v as Array).size() >= 2:
			var ma: Array = mod_v as Array
			modulo = Vector2(maxf(float(ma[0]), 0.1), maxf(float(ma[1]), 0.1))
	if _texture_dirs.has("camello_cenefa"):
		var found := _find_textures_in_dir(str(_texture_dirs["camello_cenefa"]))
		_material_specs["camello_cenefa"] = {
			"id": "camello_cenefa",
			"tile_m": modulo,
			"albedo_path": found.get("albedo", ""),
			"normal_path": found.get("normal", ""),
			"repeat_u": true,
			"repeat_v": false,
		}


func _register_material_entry(item: Dictionary) -> void:
	var mid := str(item.get("id", ""))
	if mid.is_empty():
		return
	var tile_raw: Variant = item.get("metros_uv", item.get("repeticion_m", [2.0, 2.0]))
	var tile_m := Vector2(2.0, 2.0)
	if tile_raw is Array and (tile_raw as Array).size() >= 2:
		var ta: Array = tile_raw as Array
		tile_m = Vector2(maxf(float(ta[0]), 0.1), maxf(float(ta[1]), 0.1))

	var alb_path := ""
	var nrm_path := ""
	if item.get("albedo") is Dictionary:
		var ad: Dictionary = item["albedo"] as Dictionary
		alb_path = str(ad.get("archivo", ""))
	if item.get("normal") is Dictionary:
		var nd: Dictionary = item["normal"] as Dictionary
		nrm_path = str(nd.get("archivo", ""))
	if (alb_path.is_empty() or nrm_path.is_empty()) and item.has("carpeta_texturas"):
		var found := _find_textures_in_dir(str(item["carpeta_texturas"]))
		if alb_path.is_empty():
			alb_path = str(found.get("albedo", ""))
		if nrm_path.is_empty():
			nrm_path = str(found.get("normal", ""))

	var rep_u := bool(item.get("repetir_u", item.get("repeat_u", true)))
	var rep_v := bool(item.get("repetir_v", item.get("repeat_v", true)))
	_material_specs[mid] = {
		"id": mid,
		"tile_m": tile_m,
		"albedo_path": alb_path,
		"normal_path": nrm_path,
		"aplicacion": str(item.get("aplicacion", "")),
		"repeat_u": rep_u,
		"repeat_v": rep_v,
	}


func _load_piece_metadata() -> void:
	var kit_rel := str(_catalog_paths.get("kit_santander_v4", "assets/biblioteca/comun/catalogo_kit_v4.json"))
	var kit: Variant = WorldDataLoader.load_json(resolve_asset_path(kit_rel))
	if kit is Dictionary:
		var kdict: Dictionary = kit as Dictionary
		if kdict.get("piezas") is Array:
			for pv in (kdict["piezas"] as Array):
				if not (pv is Dictionary):
					continue
				var p: Dictionary = pv as Dictionary
				if not p.has("id"):
					continue
				var min_v: Variant = p.get("min", [0.0, 0.0, 0.0])
				var max_v: Variant = p.get("max", [1.0, 1.0, 1.0])
				var v_min := Vector3.ZERO
				var v_max := Vector3.ONE
				if min_v is Array and (min_v as Array).size() >= 3:
					var mn: Array = min_v as Array
					v_min = Vector3(float(mn[0]), float(mn[1]), float(mn[2]))
				if max_v is Array and (max_v as Array).size() >= 3:
					var mx: Array = max_v as Array
					v_max = Vector3(float(mx[0]), float(mx[1]), float(mx[2]))
				_piece_meta[str(p["id"])] = {
					"min": v_min,
					"max": v_max,
					"size": v_max - v_min,
					"anchor": str(p.get("anchor", "suelo")),
					"family": str(p.get("family", "")),
				}

	var cq_rel := str(_catalog_paths.get("costa_quebrada_v2", "assets/biblioteca/local/costa_quebrada/catalogo_costa_quebrada.json"))
	var cq: Variant = WorldDataLoader.load_json(resolve_asset_path(cq_rel))
	if cq is Array:
		for iv in (cq as Array):
			if not (iv is Dictionary):
				continue
			var item: Dictionary = iv as Dictionary
			if not item.has("id"):
				continue
			var w := float(item.get("ancho_m", 1.0))
			var h := float(item.get("alto_m", 1.0))
			var d := float(item.get("fondo_m", 1.0))
			_piece_meta[str(item["id"])] = {
				"min": Vector3(-0.5 * w, 0.0, -0.5 * d),
				"max": Vector3(0.5 * w, h, 0.5 * d),
				"size": Vector3(w, h, d),
				"anchor": str(item.get("anclaje", "suelo")),
				"family": str(item.get("fam", "")),
			}


func _load_railing_catalog() -> void:
	var bar_rel := str(_catalog_paths.get("barandilla_el_camello", "assets/biblioteca/local/sardinero/el_camello/catalogo_barandilla.json"))
	var bar_v: Variant = WorldDataLoader.load_json(resolve_asset_path(bar_rel))
	if bar_v is Dictionary:
		var bdict: Dictionary = bar_v as Dictionary
		var tramos_v: Variant = bdict.get("tramos_m_estimados", {})
		if tramos_v is Dictionary:
			var tdict: Dictionary = tramos_v as Dictionary
			var d_len := float(tdict.get("doble", 6.72))
			var s_len := float(tdict.get("simple", 4.48))
			_railing_dims = Vector2(maxf(d_len, 0.5), maxf(s_len, 0.5))


func _find_textures_in_dir(dir_rel: String) -> Dictionary:
	var base_rel := dir_rel.replace("\\", "/").rstrip("/")
	var abs_dir := resolve_asset_path(base_rel)
	var da := DirAccess.open(abs_dir)
	if da == null:
		return {}

	var pngs: Array[String] = []
	da.list_dir_begin()
	var fname := da.get_next()
	while fname != "":
		if not da.current_is_dir() and fname.to_lower().ends_with(".png"):
			pngs.append(fname)
		fname = da.get_next()
	da.list_dir_end()
	pngs.sort()

	var albedo_name := ""
	var normal_name := ""
	for pref in ["_albedo.png", "color_512x128.png", "color_512.png", "_color", "_albedo"]:
		if not albedo_name.is_empty():
			break
		for p in pngs:
			if p.to_lower().contains(pref):
				albedo_name = p
				break
	for pref_n in ["_normal.png", "normal_512x128.png", "normal_512.png", "_normal"]:
		if not normal_name.is_empty():
			break
		for p in pngs:
			if p.to_lower().contains(pref_n):
				normal_name = p
				break

	return {
		"albedo": "%s/%s" % [base_rel, albedo_name] if not albedo_name.is_empty() else "",
		"normal": "%s/%s" % [base_rel, normal_name] if not normal_name.is_empty() else "",
	}


func _load_image_texture(rel_path: String) -> Dictionary:
	if rel_path.is_empty():
		return {"texture": null, "size_px": Vector2i.ZERO}
	var resolved := resolve_asset_path(rel_path)
	if not FileAccess.file_exists(resolved):
		push_warning("AssetCatalog: textura no encontrada '%s'" % resolved)
		return {"texture": null, "size_px": Vector2i.ZERO}
	var bytes := FileAccess.get_file_as_bytes(resolved)
	if bytes.is_empty():
		return {"texture": null, "size_px": Vector2i.ZERO}
	var img := Image.new()
	if img.load_png_from_buffer(bytes) != OK:
		push_warning("AssetCatalog: fallo al decodificar PNG '%s'" % resolved)
		return {"texture": null, "size_px": Vector2i.ZERO}
	var real_size := img.get_size()
	var long_edge := maxi(real_size.x, real_size.y)
	if texture_max_size > 0 and long_edge > texture_max_size:
		var scale := float(texture_max_size) / float(long_edge)
		img.resize(maxi(1, roundi(real_size.x * scale)), maxi(1, roundi(real_size.y * scale)), Image.INTERPOLATE_LANCZOS)
	if not img.has_mipmaps():
		img.generate_mipmaps()
	return {
		"texture": ImageTexture.create_from_image(img),
		"size_px": real_size,
	}


func _collect_surface_specs_recursive(node: Node, parent_xf: Transform3D, out_specs: Array[Dictionary]) -> void:
	var xf := parent_xf
	if node is Node3D:
		xf = parent_xf * (node as Node3D).transform

	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			var src := mi.mesh
			for s in range(src.get_surface_count()):
				var arrays := src.surface_get_arrays(s)
				if arrays.is_empty() or not (arrays[Mesh.ARRAY_VERTEX] is PackedVector3Array):
					continue
				var mat := mi.get_surface_override_material(s)
				if mat == null:
					mat = src.surface_get_material(s)
				out_specs.append({
					"prim": int(src.surface_get_primitive_type(s)),
					"arrays": arrays,
					"mat": mat,
					"xf": xf,
				})

	for child in node.get_children():
		_collect_surface_specs_recursive(child, xf, out_specs)


func _merge_surface_specs(specs: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var buckets: Dictionary = {}
	var bucket_order: Array[String] = []

	for sv in specs:
		var sp: Dictionary = sv as Dictionary
		var prim: int = int(sp["prim"])
		var s_arr: Array = sp["arrays"] as Array
		var mat: Material = sp["mat"] as Material
		if prim != Mesh.PRIMITIVE_TRIANGLES:
			out.append({
				"prim": prim,
				"arrays": _transform_surface_arrays(s_arr, sp["xf"] as Transform3D),
				"mat": mat,
			})
			continue
		var mat_id := str(mat.get_instance_id()) if mat != null else "null"
		var has_uv: bool = s_arr[Mesh.ARRAY_TEX_UV] is PackedVector2Array
		var has_uv2: bool = s_arr[Mesh.ARRAY_TEX_UV2] is PackedVector2Array
		var has_col: bool = s_arr[Mesh.ARRAY_COLOR] is PackedColorArray
		var key := "%s|%d|%d|%d" % [mat_id, 1 if has_uv else 0, 1 if has_uv2 else 0, 1 if has_col else 0]
		if not buckets.has(key):
			buckets[key] = []
			bucket_order.append(key)
		(buckets[key] as Array).append(sp)

	for bk in bucket_order:
		var list: Array = buckets[bk] as Array
		var first_sp: Dictionary = list[0] as Dictionary
		var first_mat: Material = first_sp["mat"] as Material
		if list.size() == 1:
			out.append({
				"prim": Mesh.PRIMITIVE_TRIANGLES,
				"arrays": _transform_surface_arrays(first_sp["arrays"] as Array, first_sp["xf"] as Transform3D),
				"mat": first_mat,
			})
			continue

		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var any_norm := false
		var any_uv := false
		for item_v in list:
			var sp: Dictionary = item_v as Dictionary
			var arr: Array = sp["arrays"] as Array
			var xf: Transform3D = sp["xf"] as Transform3D
			var src_v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX] as PackedVector3Array
			var has_n: bool = arr[Mesh.ARRAY_NORMAL] is PackedVector3Array
			var src_n: PackedVector3Array = (arr[Mesh.ARRAY_NORMAL] as PackedVector3Array) if has_n else PackedVector3Array()
			var has_u: bool = arr[Mesh.ARRAY_TEX_UV] is PackedVector2Array
			var src_u: PackedVector2Array = (arr[Mesh.ARRAY_TEX_UV] as PackedVector2Array) if has_u else PackedVector2Array()
			var has_u2: bool = arr[Mesh.ARRAY_TEX_UV2] is PackedVector2Array
			var src_u2: PackedVector2Array = (arr[Mesh.ARRAY_TEX_UV2] as PackedVector2Array) if has_u2 else PackedVector2Array()
			var has_c: bool = arr[Mesh.ARRAY_COLOR] is PackedColorArray
			var src_c: PackedColorArray = (arr[Mesh.ARRAY_COLOR] as PackedColorArray) if has_c else PackedColorArray()
			if has_n:
				any_norm = true
			if has_u:
				any_uv = true

			var norm_basis := xf.basis.inverse().transposed()
			var flip_winding := xf.basis.determinant() < 0.0
			var has_idx: bool = arr[Mesh.ARRAY_INDEX] is PackedInt32Array
			var src_idx: PackedInt32Array = (arr[Mesh.ARRAY_INDEX] as PackedInt32Array) if has_idx else PackedInt32Array()
			var count := src_idx.size() if has_idx else src_v.size()
			var tri_count := int(count / 3)
			for t in range(tri_count):
				var b_i := t * 3
				var i0: int = src_idx[b_i] if has_idx else b_i
				var i1: int = src_idx[b_i + (2 if flip_winding else 1)] if has_idx else (b_i + (2 if flip_winding else 1))
				var i2: int = src_idx[b_i + (1 if flip_winding else 2)] if has_idx else (b_i + (1 if flip_winding else 2))
				var tri_vi: Array[int] = [i0, i1, i2]
				for vi in tri_vi:
					if has_c and vi < src_c.size():
						st.set_color(src_c[vi])
					if has_u and vi < src_u.size():
						st.set_uv(src_u[vi])
					if has_u2 and vi < src_u2.size():
						st.set_uv2(src_u2[vi])
					if has_n and vi < src_n.size():
						st.set_normal((norm_basis * src_n[vi]).normalized())
					st.add_vertex(xf * src_v[vi])

		if not any_norm:
			st.generate_normals()
		if any_uv:
			st.generate_tangents()
		st.index()
		var merged_arr := st.commit_to_arrays()
		out.append({
			"prim": Mesh.PRIMITIVE_TRIANGLES,
			"arrays": merged_arr,
			"mat": first_mat,
		})

	return out


func _transform_surface_arrays(src_arrays: Array, xf: Transform3D) -> Array:
	if xf.is_equal_approx(Transform3D.IDENTITY):
		return src_arrays
	var arrays := src_arrays.duplicate()
	var norm_basis := xf.basis.inverse().transposed()
	var v_src: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array
	var verts_out := PackedVector3Array()
	verts_out.resize(v_src.size())
	for i in range(v_src.size()):
		verts_out[i] = xf * v_src[i]
	arrays[Mesh.ARRAY_VERTEX] = verts_out

	if arrays[Mesh.ARRAY_NORMAL] is PackedVector3Array:
		var n_src: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL] as PackedVector3Array
		var norms_out := PackedVector3Array()
		norms_out.resize(n_src.size())
		for i in range(n_src.size()):
			norms_out[i] = (norm_basis * n_src[i]).normalized()
		arrays[Mesh.ARRAY_NORMAL] = norms_out

	if arrays[Mesh.ARRAY_TANGENT] is PackedFloat32Array:
		var t_src: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT] as PackedFloat32Array
		var tans_out := t_src.duplicate()
		var t_cnt := int(tans_out.size() / 4)
		for i in range(t_cnt):
			var base_i := i * 4
			var tv := (xf.basis * Vector3(tans_out[base_i], tans_out[base_i + 1], tans_out[base_i + 2])).normalized()
			tans_out[base_i] = tv.x
			tans_out[base_i + 1] = tv.y
			tans_out[base_i + 2] = tv.z
		arrays[Mesh.ARRAY_TANGENT] = tans_out

	if xf.basis.determinant() < 0.0 and arrays[Mesh.ARRAY_INDEX] is PackedInt32Array:
		var i_src: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] as PackedInt32Array
		var idx_out := i_src.duplicate()
		var t_cnt2 := int(idx_out.size() / 3)
		for t in range(t_cnt2):
			var b := t * 3
			var tmp: int = idx_out[b + 1]
			idx_out[b + 1] = idx_out[b + 2]
			idx_out[b + 2] = tmp
		arrays[Mesh.ARRAY_INDEX] = idx_out

	return arrays
