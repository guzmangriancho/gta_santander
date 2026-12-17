@tool
class_name StoryActor
extends Node3D

## Controlador de rodaje para personajes modulares de Santander Stories (Pack 01).
## No implementa jugabilidad: expone vestuario, pelo/gorros, silueta, expresion,
## paleta de colores, sockets de agarre y reproduccion de animaciones editables.

enum PresetPersonaje {
	PERSONALIZADO,
	MUERGO_CHAQUETON,
	MUERGO_SALTO,
	SULA_EPOCA,
	ANDRES_EPOCA,
	NINA_PASEO_ACTUAL,
	ADULTO_PASEO_ACTUAL,
	ADULTA_PASEO_ACTUAL,
	MARINERO_EPOCA,
}

enum TonoPielPreset {
	PERSONALIZADO,
	CLARO_CANTABRO,
	MEDIO_CALIDO,
	BRONCEADO_MUELLE,
	OLIVA,
	MORENO,
	OSCURO,
}

const SKIN_PRESETS := {
	TonoPielPreset.CLARO_CANTABRO: Color(0.92, 0.77, 0.67),
	TonoPielPreset.MEDIO_CALIDO: Color(0.85, 0.67, 0.54),
	TonoPielPreset.BRONCEADO_MUELLE: Color(0.75, 0.55, 0.42),
	TonoPielPreset.OLIVA: Color(0.72, 0.58, 0.44),
	TonoPielPreset.MORENO: Color(0.54, 0.37, 0.27),
	TonoPielPreset.OSCURO: Color(0.34, 0.22, 0.16),
}

const TOP_MESHES := [
	"ropa_epoca_camisa_muelle",
	"ropa_actual_camiseta",
	"ropa_actual_sudadera",
	"ropa_actual_chaqueta_nautica",
]

const OUTER_MESHES := [
	"ropa_epoca_chaqueton_muergo",
	"ropa_epoca_chaqueton",
]

const BOTTOM_MESHES := [
	"ropa_epoca_pantalon_remangado",
	"ropa_epoca_calzon_bano",
	"ropa_actual_pantalon_vaquero",
	"ropa_actual_pantalon_corto",
	"ropa_actual_falda_paseo",
]

const FOOTWEAR_MESHES := [
	"calzado_epoca_alpargatas",
	"calzado_actual_zapatillas",
]

const HAIR_MESHES := [
	"pelo_corto_despeinado",
	"pelo_corto_peinado",
	"pelo_media_melena",
	"pelo_coleta",
	"pelo_rizado",
	"pelo_rapado",
]

const HAT_MESHES := [
	"gorro_boina_epoca",
	"gorro_gorra_marinera",
	"gorro_gorra_actual",
	"gorro_gorro_lana",
]

@export_group("Preset")
@export var preset_personaje: PresetPersonaje = PresetPersonaje.PERSONALIZADO:
	set(v):
		preset_personaje = v
		if _initialized and v != PresetPersonaje.PERSONALIZADO:
			apply_preset(v)

@export_group("Capas intercambiables")
@export_enum("ninguna", "ropa_epoca_camisa_muelle", "ropa_actual_camiseta", "ropa_actual_sudadera", "ropa_actual_chaqueta_nautica")
var prenda_superior: String = "ropa_actual_camiseta":
	set(v):
		prenda_superior = v
		_refresh_layers()

@export_enum("ninguna", "chaqueton_epoca")
var prenda_chaqueton: String = "ninguna":
	set(v):
		prenda_chaqueton = v
		_refresh_layers()

@export_enum("ninguna", "ropa_epoca_pantalon_remangado", "ropa_epoca_calzon_bano", "ropa_actual_pantalon_vaquero", "ropa_actual_pantalon_corto", "ropa_actual_falda_paseo")
var prenda_inferior: String = "ropa_actual_pantalon_vaquero":
	set(v):
		prenda_inferior = v
		_refresh_layers()

@export_enum("descalzo", "calzado_epoca_alpargatas", "calzado_actual_zapatillas")
var calzado: String = "calzado_actual_zapatillas":
	set(v):
		calzado = v
		_refresh_layers()

@export_enum("ninguno", "pelo_corto_despeinado", "pelo_corto_peinado", "pelo_media_melena", "pelo_coleta", "pelo_rizado", "pelo_rapado")
var peinado: String = "pelo_corto_peinado":
	set(v):
		peinado = v
		_refresh_layers()

@export_enum("ninguno", "gorro_boina_epoca", "gorro_gorra_marinera", "gorro_gorra_actual", "gorro_gorro_lana")
var gorro: String = "ninguno":
	set(v):
		gorro = v
		_refresh_layers()

@export_group("Paleta y rasgos")
@export var tono_piel_preset: TonoPielPreset = TonoPielPreset.MEDIO_CALIDO:
	set(v):
		tono_piel_preset = v
		if v != TonoPielPreset.PERSONALIZADO and SKIN_PRESETS.has(v):
			color_piel = SKIN_PRESETS[v]
@export var color_piel: Color = Color(0.85, 0.67, 0.54):
	set(v):
		color_piel = v
		_refresh_colors()
@export var color_pelo: Color = Color(0.22, 0.15, 0.10):
	set(v):
		color_pelo = v
		_refresh_colors()
@export var color_ojos: Color = Color(0.24, 0.38, 0.52):
	set(v):
		color_ojos = v
		_refresh_colors()
@export var color_superior: Color = Color(0.84, 0.81, 0.74):
	set(v):
		color_superior = v
		_refresh_colors()
@export var color_chaqueton: Color = Color(0.23, 0.25, 0.29):
	set(v):
		color_chaqueton = v
		_refresh_colors()
@export var color_inferior: Color = Color(0.28, 0.34, 0.42):
	set(v):
		color_inferior = v
		_refresh_colors()
@export var color_calzado: Color = Color(0.24, 0.24, 0.26):
	set(v):
		color_calzado = v
		_refresh_colors()
@export var color_gorro: Color = Color(0.18, 0.20, 0.24):
	set(v):
		color_gorro = v
		_refresh_colors()

@export_group("Silueta y rostro (Blend Shapes)")
@export_range(0.0, 1.0, 0.01) var silueta_delgada: float = 0.0:
	set(v):
		silueta_delgada = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var silueta_robusta: float = 0.0:
	set(v):
		silueta_robusta = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var silueta_hombros_anchos: float = 0.0:
	set(v):
		silueta_hombros_anchos = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var silueta_cadera_suave: float = 0.0:
	set(v):
		silueta_cadera_suave = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var cara_ancha: float = 0.0:
	set(v):
		cara_ancha = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var cara_alargada: float = 0.0:
	set(v):
		cara_alargada = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var nariz_respingona: float = 0.0:
	set(v):
		nariz_respingona = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var nariz_prominente: float = 0.0:
	set(v):
		nariz_prominente = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var cejas_marcadas: float = 0.0:
	set(v):
		cejas_marcadas = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var mejillas_llenas: float = 0.0:
	set(v):
		mejillas_llenas = v
		_refresh_blend_shapes()

@export_group("Expresion")
@export_range(0.0, 1.0, 0.01) var expr_sonrisa: float = 0.0:
	set(v):
		expr_sonrisa = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var expr_ceno: float = 0.0:
	set(v):
		expr_ceno = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var expr_sorpresa: float = 0.0:
	set(v):
		expr_sorpresa = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var expr_parpadeo: float = 0.0:
	set(v):
		expr_parpadeo = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var expr_boca_abierta: float = 0.0:
	set(v):
		expr_boca_abierta = v
		_refresh_blend_shapes()
@export_range(0.0, 1.0, 0.01) var expr_morder_moneda: float = 0.0:
	set(v):
		expr_morder_moneda = v
		_refresh_blend_shapes()

var _initialized: bool = false
var _skeleton: Skeleton3D
var _anim_player: AnimationPlayer
var _meshes_by_name: Dictionary = {}
var _materials_by_key: Dictionary = {}
var _sockets: Dictionary = {}


func _ready() -> void:
	_index_scene_nodes()
	_duplicate_instance_materials()
	_initialized = true
	if preset_personaje != PresetPersonaje.PERSONALIZADO:
		apply_preset(preset_personaje)
	else:
		_refresh_layers()
		_refresh_colors()
		_refresh_blend_shapes()


func _index_scene_nodes() -> void:
	_meshes_by_name.clear()
	_skeleton = null
	_anim_player = null
	var queue: Array[Node] = [self]
	while not queue.is_empty():
		var cur := queue.pop_front() as Node
		if cur is Skeleton3D and _skeleton == null:
			_skeleton = cur as Skeleton3D
		elif cur is AnimationPlayer and _anim_player == null:
			_anim_player = cur as AnimationPlayer
		elif cur is MeshInstance3D:
			_meshes_by_name[cur.name] = cur
		for ch in cur.get_children():
			queue.append(ch)


func _duplicate_instance_materials() -> void:
	_materials_by_key.clear()
	var seen_source: Dictionary = {}
	for mi: MeshInstance3D in _meshes_by_name.values():
		if mi.mesh == null:
			continue
		for s in range(mi.mesh.get_surface_count()):
			var src_mat := mi.get_active_material(s)
			if src_mat == null:
				continue
			var key := _normalize_mat_key(src_mat.resource_name)
			if key.is_empty():
				continue
			var dup: Material
			if seen_source.has(key):
				dup = seen_source[key]
			else:
				dup = src_mat.duplicate()
				seen_source[key] = dup
				_materials_by_key[key] = dup
			mi.set_surface_override_material(s, dup)


func _normalize_mat_key(raw: String) -> String:
	var s := raw.to_lower()
	for base_key in [
		"mat_piel",
		"mat_ojos_iris",
		"mat_cejas",
		"mat_pelo",
		"mat_ropa_superior_detalle",
		"mat_ropa_superior",
		"mat_ropa_chaqueton",
		"mat_cordel_bramante",
		"mat_ropa_inferior_detalle",
		"mat_ropa_inferior",
		"mat_calzado_suela",
		"mat_calzado",
		"mat_gorro_detalle",
		"mat_gorro",
	]:
		if s.begins_with(base_key):
			return base_key
	return s


func get_skeleton() -> Skeleton3D:
	return _skeleton


func get_animation_player() -> AnimationPlayer:
	return _anim_player


func get_animation_list() -> PackedStringArray:
	if _anim_player == null:
		return PackedStringArray()
	return _anim_player.get_animation_list()


func play_animation(anim_name: String, speed: float = 1.0, blend: float = 0.15) -> bool:
	if _anim_player == null or not _anim_player.has_animation(anim_name):
		return false
	_anim_player.play(anim_name, blend, speed)
	return true


func seek_animation(anim_name: String, time_sec: float) -> bool:
	if _anim_player == null or not _anim_player.has_animation(anim_name):
		return false
	_anim_player.play(anim_name)
	_anim_player.seek(time_sec, true)
	_anim_player.stop(true)
	return true


func get_socket_attachment(socket_name: String) -> BoneAttachment3D:
	if _skeleton == null:
		return null
	if _sockets.has(socket_name) and is_instance_valid(_sockets[socket_name]):
		return _sockets[socket_name] as BoneAttachment3D
	var idx := _skeleton.find_bone(socket_name)
	if idx < 0:
		return null
	var att := BoneAttachment3D.new()
	att.name = "Att_" + socket_name
	att.bone_name = socket_name
	_skeleton.add_child(att)
	_sockets[socket_name] = att
	return att


func attach_prop(prop: Node3D, socket_name: String, grip_marker: String = "") -> bool:
	var att := get_socket_attachment(socket_name)
	if att == null or prop == null:
		return false
	if prop.get_parent() != null:
		prop.get_parent().remove_child(prop)
	att.add_child(prop)
	if not grip_marker.is_empty():
		var marker := prop.find_child(grip_marker, true, false) as Node3D
		if marker != null:
			prop.transform = marker.transform.affine_inverse()
			return true
	prop.transform = Transform3D.IDENTITY
	return true


func detach_prop(prop: Node3D, new_parent: Node) -> bool:
	if prop == null or new_parent == null:
		return false
	var xf := prop.global_transform
	if prop.get_parent() != null:
		prop.get_parent().remove_child(prop)
	new_parent.add_child(prop)
	prop.global_transform = xf
	return true


func apply_preset(p: PresetPersonaje) -> void:
	match p:
		PresetPersonaje.MUERGO_CHAQUETON:
			prenda_superior = "ropa_epoca_camisa_muelle"
			prenda_chaqueton = "chaqueton_epoca"
			prenda_inferior = "ropa_epoca_pantalon_remangado"
			calzado = "descalzo"
			peinado = "pelo_corto_despeinado"
			gorro = "gorro_boina_epoca"
			tono_piel_preset = TonoPielPreset.BRONCEADO_MUELLE
			color_pelo = Color(0.14, 0.10, 0.08)
			color_ojos = Color(0.24, 0.22, 0.16)
			color_superior = Color(0.76, 0.72, 0.63)
			color_chaqueton = Color(0.20, 0.21, 0.24)
			color_inferior = Color(0.32, 0.29, 0.25)
			color_gorro = Color(0.16, 0.16, 0.19)
			silueta_delgada = 0.0
			silueta_robusta = 0.35
			silueta_hombros_anchos = 0.45
			cejas_marcadas = 0.65
			nariz_prominente = 0.30
		PresetPersonaje.MUERGO_SALTO:
			prenda_superior = "ninguna"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_epoca_calzon_bano"
			calzado = "descalzo"
			peinado = "pelo_corto_despeinado"
			gorro = "ninguno"
			tono_piel_preset = TonoPielPreset.BRONCEADO_MUELLE
			color_pelo = Color(0.13, 0.09, 0.07)
			color_inferior = Color(0.42, 0.38, 0.32)
			silueta_delgada = 0.0
			silueta_robusta = 0.35
			silueta_hombros_anchos = 0.45
			cejas_marcadas = 0.65
		PresetPersonaje.SULA_EPOCA:
			prenda_superior = "ropa_epoca_camisa_muelle"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_epoca_pantalon_remangado"
			calzado = "calzado_epoca_alpargatas"
			peinado = "pelo_corto_peinado"
			gorro = "gorro_gorra_marinera"
			tono_piel_preset = TonoPielPreset.MEDIO_CALIDO
			color_pelo = Color(0.32, 0.21, 0.12)
			color_superior = Color(0.84, 0.80, 0.72)
			color_inferior = Color(0.28, 0.32, 0.38)
			color_gorro = Color(0.18, 0.24, 0.34)
			silueta_delgada = 0.40
			silueta_robusta = 0.0
			nariz_respingona = 0.40
		PresetPersonaje.ANDRES_EPOCA:
			prenda_superior = "ropa_epoca_camisa_muelle"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_actual_pantalon_corto"
			calzado = "calzado_epoca_alpargatas"
			peinado = "pelo_corto_peinado"
			gorro = "ninguno"
			tono_piel_preset = TonoPielPreset.CLARO_CANTABRO
			color_pelo = Color(0.38, 0.26, 0.15)
			color_superior = Color(0.90, 0.88, 0.83)
			color_inferior = Color(0.26, 0.30, 0.38)
			silueta_delgada = 0.20
			silueta_robusta = 0.0
		PresetPersonaje.NINA_PASEO_ACTUAL:
			prenda_superior = "ropa_actual_sudadera"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_actual_falda_paseo"
			calzado = "calzado_actual_zapatillas"
			peinado = "pelo_coleta"
			gorro = "ninguno"
			tono_piel_preset = TonoPielPreset.CLARO_CANTABRO
			color_pelo = Color(0.42, 0.28, 0.16)
			color_superior = Color(0.80, 0.38, 0.32)
			color_inferior = Color(0.22, 0.32, 0.48)
			color_calzado = Color(0.85, 0.84, 0.82)
			silueta_delgada = 0.25
			mejillas_llenas = 0.35
		PresetPersonaje.ADULTO_PASEO_ACTUAL:
			prenda_superior = "ropa_actual_chaqueta_nautica"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_actual_pantalon_vaquero"
			calzado = "calzado_actual_zapatillas"
			peinado = "pelo_corto_peinado"
			gorro = "ninguno"
			tono_piel_preset = TonoPielPreset.MEDIO_CALIDO
			color_pelo = Color(0.18, 0.13, 0.10)
			color_superior = Color(0.16, 0.36, 0.56)
			color_inferior = Color(0.22, 0.26, 0.34)
			color_calzado = Color(0.25, 0.26, 0.28)
		PresetPersonaje.ADULTA_PASEO_ACTUAL:
			prenda_superior = "ropa_actual_sudadera"
			prenda_chaqueton = "ninguna"
			prenda_inferior = "ropa_actual_falda_paseo"
			calzado = "calzado_actual_zapatillas"
			peinado = "pelo_media_melena"
			gorro = "ninguno"
			tono_piel_preset = TonoPielPreset.OLIVA
			color_pelo = Color(0.28, 0.16, 0.10)
			color_superior = Color(0.76, 0.68, 0.54)
			color_inferior = Color(0.22, 0.28, 0.34)
			silueta_delgada = 0.20
			silueta_cadera_suave = 0.55
		PresetPersonaje.MARINERO_EPOCA:
			prenda_superior = "ropa_epoca_camisa_muelle"
			prenda_chaqueton = "chaqueton_epoca"
			prenda_inferior = "ropa_epoca_pantalon_remangado"
			calzado = "calzado_epoca_alpargatas"
			peinado = "pelo_corto_despeinado"
			gorro = "gorro_boina_epoca"
			tono_piel_preset = TonoPielPreset.BRONCEADO_MUELLE
			color_pelo = Color(0.16, 0.12, 0.09)
			color_superior = Color(0.78, 0.74, 0.66)
			color_chaqueton = Color(0.19, 0.22, 0.26)
			color_inferior = Color(0.28, 0.26, 0.24)
			silueta_hombros_anchos = 0.65
			silueta_robusta = 0.25
			cejas_marcadas = 0.55
	_refresh_layers()
	_refresh_colors()
	_refresh_blend_shapes()


func _refresh_layers() -> void:
	if not _initialized:
		return
	for mname: String in TOP_MESHES:
		_set_mesh_visible(mname, mname == prenda_superior)
	for mname: String in OUTER_MESHES:
		_set_mesh_visible(mname, prenda_chaqueton == "chaqueton_epoca")
	for mname: String in BOTTOM_MESHES:
		_set_mesh_visible(mname, mname == prenda_inferior)
	for mname: String in FOOTWEAR_MESHES:
		_set_mesh_visible(mname, mname == calzado)
	for mname: String in HAIR_MESHES:
		_set_mesh_visible(mname, mname == peinado)
	for mname: String in HAT_MESHES:
		_set_mesh_visible(mname, mname == gorro)
	_refresh_blend_shapes()


func _set_mesh_visible(mname: String, vis: bool) -> void:
	if _meshes_by_name.has(mname):
		(_meshes_by_name[mname] as MeshInstance3D).visible = vis


func _refresh_colors() -> void:
	if not _initialized:
		return
	_set_mat_color("mat_piel", color_piel)
	_set_mat_color("mat_pelo", color_pelo)
	_set_mat_color("mat_cejas", color_pelo.darkened(0.12))
	_set_mat_color("mat_ojos_iris", color_ojos)
	_set_mat_color("mat_ropa_superior", color_superior)
	_set_mat_color("mat_ropa_superior_detalle", color_superior.darkened(0.18))
	_set_mat_color("mat_ropa_chaqueton", color_chaqueton)
	_set_mat_color("mat_ropa_inferior", color_inferior)
	_set_mat_color("mat_ropa_inferior_detalle", color_inferior.darkened(0.22))
	_set_mat_color("mat_calzado", color_calzado)
	_set_mat_color("mat_gorro", color_gorro)


func _set_mat_color(key: String, col: Color) -> void:
	if _materials_by_key.has(key):
		var mat := _materials_by_key[key] as BaseMaterial3D
		if mat != null:
			mat.albedo_color = col


func _refresh_blend_shapes() -> void:
	if not _initialized:
		return
	var has_top := prenda_superior != "ninguna" or prenda_chaqueton != "ninguna"
	var has_bottom := prenda_inferior != "ninguna" and prenda_inferior != "ropa_epoca_calzon_bano"

	var weights := {
		"silueta_delgada": silueta_delgada,
		"silueta_robusta": silueta_robusta,
		"silueta_hombros_anchos": silueta_hombros_anchos,
		"silueta_cadera_suave": silueta_cadera_suave,
		"cara_ancha": cara_ancha,
		"cara_alargada": cara_alargada,
		"nariz_respingona": nariz_respingona,
		"nariz_prominente": nariz_prominente,
		"cejas_marcadas": cejas_marcadas,
		"mejillas_llenas": mejillas_llenas,
		"expr_sonrisa": expr_sonrisa,
		"expr_ceno": expr_ceno,
		"expr_sorpresa": expr_sorpresa,
		"expr_parpadeo": expr_parpadeo,
		"expr_boca_abierta": expr_boca_abierta,
		"expr_morder_moneda": expr_morder_moneda,
		"ocultar_torso_bajo_ropa": 1.0 if has_top else 0.0,
		"ocultar_piernas_bajo_ropa": 1.0 if has_bottom else 0.0,
	}

	for mi: MeshInstance3D in _meshes_by_name.values():
		if mi.mesh == null:
			continue
		for sk_name: String in weights.keys():
			var idx := mi.find_blend_shape_by_name(sk_name)
			if idx >= 0:
				mi.set_blend_shape_value(idx, float(weights[sk_name]))
