extends SceneTree
## godot --headless --path game --script res://santander_stories/pack_01_raqueros/escenas_prueba/MuergoSmokeTest.gd

const PLATO := preload("res://santander_stories/pack_01_raqueros/escenas_prueba/PlatoPruebaPack01.tscn")
const VARIANTES := ["Muergo01Redondo", "Muergo02Alargado", "Muergo03Cuadrado"]
var _fallos := 0


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, etiqueta: String) -> void:
	if not ok:
		_fallos += 1
	print(("PASS " if ok else "FAIL ") + etiqueta)


func _run() -> void:
	var plato := PLATO.instantiate() as Node3D
	root.add_child(plato)
	await process_frame
	var personajes := plato.get_node("Personajes")
	_check(personajes.get_child_count() == VARIANTES.size(), "solo tres variantes activas")
	var cabezas: Array[float] = []
	for variante: String in VARIANTES:
		var actor := personajes.get_node_or_null(variante) as Node3D
		_check(actor != null, variante + " instanciado")
		if actor == null:
			continue
		var modelo := actor.get_node("Modelo") as Node3D
		var mallas := modelo.find_children("*", "MeshInstance3D", true, false)
		_check(mallas.size() >= 30, variante + " mallas importadas")
		_check(modelo.find_children("*", "AnimationPlayer", true, false).is_empty(), variante + " sin clips")
		var suelo := INF
		var altura := -INF
		for parte: MeshInstance3D in mallas:
			var caja := parte.global_transform * parte.get_aabb()
			suelo = minf(suelo, caja.position.y)
			altura = maxf(altura, caja.end.y)
		_check(absf(suelo) < 0.015 and altura > 1.35 and altura < 1.85, "%s apoyo y altura (%.3f a %.3f m)" % [variante, suelo, altura])
		var cabeza := modelo.find_child("Cabeza piel", true, false) as MeshInstance3D
		_check(cabeza != null, variante + " cabeza como pieza separada")
		if cabeza != null:
			cabezas.append(cabeza.get_aabb().size.x * cabeza.global_basis.x.length())
	if cabezas.size() == VARIANTES.size():
		_check(not is_equal_approx(cabezas[0], cabezas[1]) and not is_equal_approx(cabezas[1], cabezas[2]) and not is_equal_approx(cabezas[0], cabezas[2]), "tres anchos de cabeza distintos")
	var props := plato.get_node("Objetos")
	_check(props.has_node("MonedaRaqueros") and props.has_node("PiedraFondo"), "moneda y piedra independientes")
	var papel := props.get_node_or_null("PapelBlanco") as StoryProp
	_check(papel != null, "papel independiente")
	if papel != null:
		papel.estado_papel = "suelto"
		_check((papel.get_node("Suelto") as Node3D).visible and not (papel.get_node("Envuelto") as Node3D).visible, "papel alterna envuelto/suelto")
	print("MUERGO_RESULT failures=", _fallos)
	quit(1 if _fallos > 0 else 0)
