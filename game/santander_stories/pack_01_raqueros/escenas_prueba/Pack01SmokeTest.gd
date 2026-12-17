extends SceneTree
## Smoke test headless para Godot 4.7:
## godot --headless --path game --script res://santander_stories/pack_01_raqueros/escenas_prueba/Pack01SmokeTest.gd

const ACT_ADULTO := preload("res://santander_stories/pack_01_raqueros/personajes/ActorAdulto.tscn")
const ACT_NINO := preload("res://santander_stories/pack_01_raqueros/personajes/ActorNino.tscn")
const PROP_MONEDA := preload("res://santander_stories/pack_01_raqueros/objetos/MonedaRaqueros.tscn")
const PROP_PAPEL := preload("res://santander_stories/pack_01_raqueros/objetos/PapelBlanco.tscn")
const PROP_PIEDRA := preload("res://santander_stories/pack_01_raqueros/objetos/PiedraFondo.tscn")

var fails: int = 0


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, label: String) -> void:
	if not ok:
		fails += 1
	print(("PASS " if ok else "FAIL "), label)


func _run() -> void:
	var stage := Node3D.new()
	root.add_child(stage)

	var adult := ACT_ADULTO.instantiate() as StoryActor
	var child := ACT_NINO.instantiate() as StoryActor
	stage.add_child(adult)
	stage.add_child(child)
	await process_frame

	var sk_a := adult.get_skeleton()
	var sk_c := child.get_skeleton()
	_check(sk_a != null and sk_c != null, "esqueletos presentes en adulto y nino")
	if sk_a != null and sk_c != null:
		_check(sk_a.get_bone_count() == sk_c.get_bone_count() and sk_a.get_bone_count() == 60, "paridad de 60 huesos")
		var same_names := true
		for i in range(sk_a.get_bone_count()):
			if sk_a.get_bone_name(i) != sk_c.get_bone_name(i) or sk_a.get_bone_parent(i) != sk_c.get_bone_parent(i):
				same_names = false
				break
		_check(same_names, "jerarquia y nombres de huesos identicos")
		for sock in ["Socket_Hand_R", "Socket_Hand_L", "Socket_Mouth", "Socket_Head", "Head"]:
			_check(sk_a.find_bone(sock) >= 0 and sk_c.find_bone(sock) >= 0, "socket/hueso " + sock)

	var expected_anims := ["peso_pie_a_pie", "caminar_pasos", "coger_y_mostrar", "pose_sentado", "pose_antes_salto", "pose_moneda_dientes"]
	var anims_a := adult.get_animation_list()
	var anims_c := child.get_animation_list()
	for anim_name in expected_anims:
		_check(anims_a.has(anim_name) and anims_c.has(anim_name), "animacion " + anim_name)

	# Cambio de capas y presets sin rehacer el modelo
	child.apply_preset(StoryActor.PresetPersonaje.MUERGO_CHAQUETON)
	_check(child.prenda_chaqueton == "chaqueton_epoca", "preset muergo con chaqueton")
	child.apply_preset(StoryActor.PresetPersonaje.MUERGO_SALTO)
	_check(child.prenda_chaqueton == "ninguna" and child.prenda_inferior == "ropa_epoca_calzon_bano", "muergo sin chaqueton para el salto")
	child.apply_preset(StoryActor.PresetPersonaje.NINA_PASEO_ACTUAL)
	_check(child.peinado == "pelo_coleta" and child.prenda_inferior == "ropa_actual_falda_paseo", "nina actual intercambiable")

	# Blend shapes y animacion
	child.silueta_robusta = 0.5
	child.expr_morder_moneda = 1.0
	_check(child.seek_animation("pose_moneda_dientes", 0.1), "seek pose_moneda_dientes")

	# Moneda: sujetar en mano, entre dientes y soltar aparte conservando global_transform
	var coin := PROP_MONEDA.instantiate() as StoryProp
	stage.add_child(coin)
	_check(coin.attach_to_actor(child, "Socket_Hand_R", "Grip_Hand"), "moneda acoplada a mano derecha")
	await process_frame
	_check(coin.attach_to_actor(child, "Socket_Mouth", "Grip_Teeth"), "moneda acoplada entre dientes")
	await process_frame
	var world_before := coin.global_transform.origin
	_check(coin.release_to_parent(stage), "moneda soltada al escenario")
	await process_frame
	_check(coin.get_parent() == stage and coin.global_transform.origin.distance_to(world_before) < 0.005, "moneda conserva transformacion al soltarla")

	var papel := PROP_PAPEL.instantiate() as StoryProp
	var piedra := PROP_PIEDRA.instantiate() as StoryProp
	stage.add_child(papel)
	stage.add_child(piedra)
	papel.estado_papel = "suelto"
	_check((papel.get_node("Suelto") as Node3D).visible and not (papel.get_node("Envuelto") as Node3D).visible, "papel blanco alterna envuelto/suelto")

	print("PACK01_RESULT failures=", fails)
	quit(1 if fails > 0 else 0)
