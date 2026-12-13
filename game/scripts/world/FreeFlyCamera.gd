class_name FreeFlyCamera
extends Camera3D

## Inspection camera with smooth WASD+QE flight, speed scaling, and continuous Santander landmark hotkeys [1]-[8].

@export var base_speed: float = 180.0
@export var boost_multiplier: float = 3.5
@export var mouse_sensitivity: float = 0.0028

var _yaw: float = 0.0
var _pitch: float = -0.45
var _dragging: bool = false
var _presets: Array[Dictionary] = [
	{"name": "Centro / Paseo de Pereda", "pos": Vector3(34.3, 265.0, 312.0), "target": Vector3(34.3, 12.0, -8.2)},
	{"name": "El Sardinero / Piquio", "pos": Vector3(1637.0, 250.0, -973.0), "target": Vector3(1397.1, 12.0, -1293.3)},
	{"name": "Aeropuerto de Parayas", "pos": Vector3(-2064.0, 345.0, 4505.0), "target": Vector3(-1564.4, 5.0, 3885.5)},
	{"name": "Isla de Somo / El Puntal", "pos": Vector3(3608.0, 365.0, 1390.0), "target": Vector3(3608.0, 10.0, 640.0)},
	{"name": "Mortera / Canal Sur", "pos": Vector3(-10161.0, 420.0, 2598.0), "target": Vector3(-10341.3, 45.0, 1918.5)},
	{"name": "Liencres / Dunas Valdearenas", "pos": Vector3(-12392.0, 380.0, 1640.0), "target": Vector3(-12042.0, 35.0, 990.0)},
	{"name": "Cabo Mayor / Costa Norte", "pos": Vector3(625.0, 340.0, -2610.0), "target": Vector3(884.9, 45.0, -3130.4)},
	{"name": "Panoramica Isla Completa", "pos": Vector3(3500.0, 4800.0, 7200.0), "target": Vector3(-2800.0, 20.0, 600.0)},
]

signal preset_selected(preset_name: String, new_pos: Vector3)


func _ready() -> void:
	far = 26000.0
	near = 1.0


func configure_presets_from_world(landmarks: Array) -> void:
	if landmarks.is_empty():
		jump_to_preset(0)
		return
	var loaded: Array[Dictionary] = []
	for lm in landmarks:
		var cp: Array = lm["camera_pos_world"]
		var tg: Array = lm["target_world"]
		loaded.append({
			"name": str(lm["name"]),
			"pos": Vector3(float(cp[0]), float(cp[1]), float(cp[2])),
			"target": Vector3(float(tg[0]), float(tg[1]), float(tg[2])),
		})
	_presets = loaded
	jump_to_preset(0)


func jump_to_preset(idx: int) -> void:
	if idx < 0 or idx >= _presets.size():
		return
	var p: Dictionary = _presets[idx]
	focus_on(p["target"], p["pos"])
	preset_selected.emit(str(p["name"]), global_position)


func focus_on(target_pos: Vector3, eye_pos: Vector3) -> void:
	global_position = eye_pos
	look_at(target_pos, Vector3.UP)
	var euler := global_rotation
	_pitch = euler.x
	_yaw = euler.y


func set_camera_active(active: bool) -> void:
	current = active
	if active:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	else:
		_dragging = false
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _unhandled_input(event: InputEvent) -> void:
	if not current:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if (event as InputEventKey).keycode == KEY_ESCAPE and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if (mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT) and mb.pressed and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			base_speed = clampf(base_speed * 1.20, 15.0, 2500.0)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			base_speed = clampf(base_speed / 1.20, 15.0, 2500.0)
	elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mm := event as InputEventMouseMotion
		_yaw -= mm.relative.x * mouse_sensitivity
		_pitch = clampf(_pitch - mm.relative.y * mouse_sensitivity, -1.48, 1.48)
		rotation = Vector3(_pitch, _yaw, 0.0)


func _process(delta: float) -> void:
	if not current:
		return
	# Adaptive clip planes improve depth buffer precision near coastal shorelines and aerial views
	var h := absf(global_position.y)
	if h < 30.0:
		near = 0.5
	elif h < 250.0:
		near = 1.0
	else:
		near = clampf(h * 0.012, 1.0, 20.0)

	var move := Vector3.ZERO
	# Minecraft-style: WASD moves only on the horizontal plane (yaw only)
	var fwd := Vector3(-sin(_yaw), 0.0, -cos(_yaw))
	var right := Vector3(cos(_yaw), 0.0, -sin(_yaw))

	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		move += fwd
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		move -= fwd
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		move += right
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		move -= right
	if Input.is_physical_key_pressed(KEY_SPACE):
		move += Vector3.UP
	if Input.is_physical_key_pressed(KEY_CTRL):
		move += Vector3.DOWN

	if move.length_squared() > 0.0001:
		var speed := base_speed
		if Input.is_physical_key_pressed(KEY_SHIFT):
			speed *= boost_multiplier
		global_position += move.normalized() * speed * delta
