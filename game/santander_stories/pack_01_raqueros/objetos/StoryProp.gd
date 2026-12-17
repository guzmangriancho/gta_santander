@tool
class_name StoryProp
extends Node3D

## Objeto independiente de rodaje (moneda, papel blanco o piedra).
## Permite acoplarse a un socket del actor (mano o dientes) y soltarse
## al escenario conservando su transformacion global para animarlo aparte.

@export var escala_visual: float = 1.0:
	set(v):
		escala_visual = maxf(v, 0.05)
		_apply_scale()

@export_enum("envuelto", "suelto") var estado_papel: String = "envuelto":
	set(v):
		estado_papel = v
		_apply_paper_state()


func _ready() -> void:
	_apply_scale()
	_apply_paper_state()


func attach_to_actor(actor: StoryActor, socket_name: String = "Socket_Hand_R", grip_marker: String = "Grip_Hand") -> bool:
	if actor == null:
		return false
	return actor.attach_prop(self, socket_name, grip_marker)


func release_to_parent(new_parent: Node) -> bool:
	if new_parent == null:
		return false
	var xf := global_transform
	if get_parent() != null:
		get_parent().remove_child(self)
	new_parent.add_child(self)
	global_transform = xf
	return true


func _apply_scale() -> void:
	var visual := get_node_or_null("Visual") as Node3D
	if visual != null:
		visual.scale = Vector3.ONE * escala_visual
		return
	for ch in get_children():
		if ch is Node3D:
			(ch as Node3D).scale = Vector3.ONE * escala_visual


func _apply_paper_state() -> void:
	var env := get_node_or_null("Envuelto") as Node3D
	var sue := get_node_or_null("Suelto") as Node3D
	if env != null:
		env.visible = estado_papel == "envuelto"
	if sue != null:
		sue.visible = estado_papel == "suelto"
