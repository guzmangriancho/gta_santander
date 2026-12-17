extends Node3D

## Plato de prueba aislado para dirigir y revisar el Pack 01 de Santander Stories.
## Teclas 1-6: previsualizar animaciones base | Espacio: alternar moneda en mano / boca / suelta.

const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")
const ACT_ADULTO := preload("res://santander_stories/pack_01_raqueros/personajes/ActorAdulto.tscn")
const ACT_NINO := preload("res://santander_stories/pack_01_raqueros/personajes/ActorNino.tscn")
const PROP_MONEDA := preload("res://santander_stories/pack_01_raqueros/objetos/MonedaRaqueros.tscn")
const PROP_PAPEL := preload("res://santander_stories/pack_01_raqueros/objetos/PapelBlanco.tscn")
const PROP_PIEDRA := preload("res://santander_stories/pack_01_raqueros/objetos/PiedraFondo.tscn")

var _actors: Array[StoryActor] = []
var _muergo_salto: StoryActor
var _moneda: StoryProp
var _coin_mode: int = 0


func _ready() -> void:
	_setup_lighting_and_floor()
	_spawn_cast()


func _setup_lighting_and_floor() -> void:
	var env_node := WorldEnvironment.new()
	env_node.environment = DAYLIGHT.make_environment()
	add_child(env_node)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
	sun.light_energy = DAYLIGHT.SUN_ENERGY
	sun.light_color = DAYLIGHT.SUN_COLOR
	sun.shadow_enabled = true
	add_child(sun)

	var floor_mesh := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(14.0, 10.0)
	floor_mesh.mesh = plane
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.66, 0.65, 0.62)
	mat.roughness = 0.90
	floor_mesh.material_override = mat
	add_child(floor_mesh)

	var cam := Camera3D.new()
	cam.position = Vector3(0.0, 1.55, 4.6)
	add_child(cam)
	cam.look_at(Vector3(0.0, 0.95, 0.0), Vector3.UP)
	cam.current = true


func _spawn_cast() -> void:
	var specs := [
		[ACT_NINO, StoryActor.PresetPersonaje.MUERGO_CHAQUETON, Vector3(-2.4, 0.0, 0.0), "peso_pie_a_pie"],
		[ACT_NINO, StoryActor.PresetPersonaje.MUERGO_SALTO, Vector3(-1.3, 0.0, 0.0), "pose_moneda_dientes"],
		[ACT_NINO, StoryActor.PresetPersonaje.SULA_EPOCA, Vector3(-0.3, 0.0, 0.0), "coger_y_mostrar"],
		[ACT_NINO, StoryActor.PresetPersonaje.NINA_PASEO_ACTUAL, Vector3(0.7, 0.0, 0.0), "peso_pie_a_pie"],
		[ACT_ADULTO, StoryActor.PresetPersonaje.ADULTO_PASEO_ACTUAL, Vector3(1.8, 0.0, 0.0), "caminar_pasos"],
		[ACT_ADULTO, StoryActor.PresetPersonaje.MARINERO_EPOCA, Vector3(2.9, 0.0, 0.0), "peso_pie_a_pie"],
	]
	for item: Array in specs:
		var actor := (item[0] as PackedScene).instantiate() as StoryActor
		actor.preset_personaje = item[1]
		actor.position = item[2]
		add_child(actor)
		actor.play_animation(str(item[3]))
		_actors.append(actor)
		if item[1] == StoryActor.PresetPersonaje.MUERGO_SALTO:
			_muergo_salto = actor
			_muergo_salto.expr_morder_moneda = 1.0

	_moneda = PROP_MONEDA.instantiate() as StoryProp
	add_child(_moneda)
	if _muergo_salto != null:
		_moneda.attach_to_actor(_muergo_salto, "Socket_Mouth", "Grip_Teeth")

	var piedra := PROP_PIEDRA.instantiate() as StoryProp
	piedra.position = Vector3(-0.85, 0.0, 0.95)
	add_child(piedra)

	var papel := PROP_PAPEL.instantiate() as StoryProp
	papel.estado_papel = "envuelto"
	papel.position = Vector3(-0.45, 0.02, 0.95)
	add_child(papel)


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	var kc := (event as InputEventKey).keycode
	var anims: Array[String] = ["peso_pie_a_pie", "caminar_pasos", "coger_y_mostrar", "pose_sentado", "pose_antes_salto", "pose_moneda_dientes"]
	if kc >= KEY_1 and kc <= KEY_6:
		var target := anims[kc - KEY_1]
		for a in _actors:
			a.play_animation(target)
	elif kc == KEY_SPACE and _muergo_salto != null and _moneda != null:
		_coin_mode = (_coin_mode + 1) % 3
		if _coin_mode == 0:
			_moneda.attach_to_actor(_muergo_salto, "Socket_Mouth", "Grip_Teeth")
		elif _coin_mode == 1:
			_moneda.attach_to_actor(_muergo_salto, "Socket_Hand_R", "Grip_Hand")
		else:
			_moneda.release_to_parent(self)
