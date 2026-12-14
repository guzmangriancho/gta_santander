class_name PedestrianController
extends CharacterBody3D

## Human-scale (1.75m) pedestrian controller with walk/jog/sprint paces,
## smooth acceleration inertia, automatic curb step-up, and orbit camera.

const WALK_SPEED_MS := 1.39    # ~5.0 km/h
const JOG_SPEED_MS := 3.06     # ~11.0 km/h
const SPRINT_SPEED_MS := 5.56  # ~20.0 km/h
const MAX_STEP_HEIGHT := 0.26
const MIN_STEP_HEIGHT := 0.025
const STEP_TREAD_PROBE := 0.04

@export var accel_rate: float = 9.0
@export var decel_rate: float = 11.0
@export var jump_speed: float = 4.5
@export var camera_dist_m: float = 3.4
@export var camera_height_m: float = 1.52
@export var mouse_sensitivity: float = 0.0028

var _active: bool = false
var _walk_toggled: bool = false
var _pace_label: String = "Trotar"
var _slope_percent: float = 0.0

var _cam_yaw: float = 0.0
var _cam_pitch: float = -0.22
var _rmb_dragging: bool = false
var _stride_phase: float = 0.0
var _visual_y_smooth: float = 0.0

var _col_shape: CollisionShape3D
var _visual_root: Node3D
var _leg_l: Node3D
var _leg_r: Node3D
var _arm_l: Node3D
var _arm_r: Node3D
var _cam_pivot: Node3D
var _camera: Camera3D

var _settle_frames: int = 0
var _settle_world_pos: Vector3 = Vector3.ZERO
var _settle_yaw: float = 0.0


func _ready() -> void:
	collision_layer = 16
	collision_mask = 1 | 2 | 4 | 8
	floor_max_angle = deg_to_rad(48.0)
	floor_snap_length = 0.28
	safe_margin = 0.02

	_col_shape = CollisionShape3D.new()
	_col_shape.name = "BodyCapsule"
	var cap := CapsuleShape3D.new()
	cap.radius = 0.30
	cap.height = 1.75
	_col_shape.shape = cap
	_col_shape.position = Vector3(0.0, 0.875, 0.0)
	add_child(_col_shape)

	_build_mannequin()
	_build_camera()
	set_active(false)


func _build_mannequin() -> void:
	_visual_root = Node3D.new()
	_visual_root.name = "VisualRoot"
	add_child(_visual_root)

	var pants_mat := StandardMaterial3D.new()
	pants_mat.albedo_color = Color(0.18, 0.24, 0.36)
	pants_mat.roughness = 0.85

	var jacket_mat := StandardMaterial3D.new()
	jacket_mat.albedo_color = Color(0.24, 0.56, 0.78)
	jacket_mat.roughness = 0.72

	var skin_mat := StandardMaterial3D.new()
	skin_mat.albedo_color = Color(0.88, 0.72, 0.60)
	skin_mat.roughness = 0.75

	var visor_mat := StandardMaterial3D.new()
	visor_mat.albedo_color = Color(0.10, 0.12, 0.16)
	visor_mat.roughness = 0.25

	# Hinged legs (hips at y = 0.84, feet bottom at y = 0.02)
	_leg_l = Node3D.new()
	_leg_l.position = Vector3(-0.11, 0.84, 0.0)
	_visual_root.add_child(_leg_l)
	_add_part(_leg_l, "LegLMesh", Vector3(0.14, 0.82, 0.15), Vector3(0.0, -0.41, 0.0), pants_mat)

	_leg_r = Node3D.new()
	_leg_r.position = Vector3(0.11, 0.84, 0.0)
	_visual_root.add_child(_leg_r)
	_add_part(_leg_r, "LegRMesh", Vector3(0.14, 0.82, 0.15), Vector3(0.0, -0.41, 0.0), pants_mat)

	# Torso (0.84m .. 1.44m)
	_add_part(_visual_root, "Torso", Vector3(0.42, 0.60, 0.24), Vector3(0.0, 1.14, 0.0), jacket_mat)

	# Hinged arms
	_arm_l = Node3D.new()
	_arm_l.position = Vector3(-0.28, 1.40, 0.0)
	_visual_root.add_child(_arm_l)
	_add_part(_arm_l, "ArmLMesh", Vector3(0.12, 0.56, 0.12), Vector3(0.0, -0.28, 0.0), jacket_mat)

	_arm_r = Node3D.new()
	_arm_r.position = Vector3(0.28, 1.40, 0.0)
	_visual_root.add_child(_arm_r)
	_add_part(_arm_r, "ArmRMesh", Vector3(0.12, 0.56, 0.12), Vector3(0.0, -0.28, 0.0), jacket_mat)

	# Head & visor (1.46m .. 1.75m top)
	_add_part(_visual_root, "Head", Vector3(0.24, 0.27, 0.24), Vector3(0.0, 1.615, 0.0), skin_mat)
	_add_part(_visual_root, "Visor", Vector3(0.18, 0.06, 0.04), Vector3(0.0, 1.63, -0.12), visor_mat)


func _add_part(parent: Node3D, node_name: String, sz: Vector3, pos: Vector3, mat: Material) -> void:
	var bm := BoxMesh.new()
	bm.size = sz
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = bm
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)


func _build_camera() -> void:
	_cam_pivot = Node3D.new()
	_cam_pivot.name = "CamPivot"
	_cam_pivot.top_level = true
	add_child(_cam_pivot)

	_camera = Camera3D.new()
	_camera.name = "PedestrianCamera"
	_camera.near = 0.15
	_camera.far = 16000.0
	_camera.fov = 72.0
	_cam_pivot.add_child(_camera)


func set_active(active: bool) -> void:
	_active = active
	visible = active
	set_physics_process(active)
	set_process(active)
	set_process_unhandled_input(active)
	if _col_shape != null:
		_col_shape.set_deferred("disabled", not active)
	if _camera != null:
		_camera.current = active
	if not active:
		_rmb_dragging = false
		velocity = Vector3.ZERO
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func get_camera() -> Camera3D:
	return _camera


func teleport_to(world_pos: Vector3, yaw_rad: float) -> void:
	velocity = Vector3.ZERO
	_visual_y_smooth = 0.0
	_cam_yaw = yaw_rad
	_cam_pitch = -0.22
	global_position = world_pos + Vector3(0.0, 1.2, 0.0)
	if _visual_root != null:
		_visual_root.rotation = Vector3(0.0, yaw_rad, 0.0)
	_settle_world_pos = world_pos
	_settle_yaw = yaw_rad
	_settle_frames = 2
	_sync_camera()
	reset_physics_interpolation()
	if _cam_pivot != null:
		_cam_pivot.reset_physics_interpolation()
	if _camera != null:
		_camera.reset_physics_interpolation()


func get_speed_kmh() -> float:
	return Vector2(velocity.x, velocity.z).length() * 3.6


func get_pace_label() -> String:
	return _pace_label


func get_slope_percent() -> float:
	return _slope_percent


func _unhandled_input(event: InputEvent) -> void:
	if not _active:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var kc := (event as InputEventKey).keycode
		if kc == KEY_C:
			_walk_toggled = not _walk_toggled
		elif kc == KEY_ESCAPE and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT:
			_rmb_dragging = mb.pressed
		elif mb.button_index == MOUSE_BUTTON_LEFT and mb.pressed:
			if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
				Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			else:
				Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event is InputEventMouseMotion:
		if _rmb_dragging or Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			var mm := event as InputEventMouseMotion
			_cam_yaw = wrapf(_cam_yaw - mm.relative.x * mouse_sensitivity, -PI, PI)
			_cam_pitch = clampf(_cam_pitch - mm.relative.y * mouse_sensitivity, -0.85, 0.55)


func _physics_process(delta: float) -> void:
	if not _active:
		return

	if _settle_frames > 0:
		_settle_frames -= 1
		if _settle_frames == 0:
			var space := get_world_3d().direct_space_state
			var q := PhysicsRayQueryParameters3D.create(
				_settle_world_pos + Vector3(0.0, 8.0, 0.0),
				_settle_world_pos + Vector3(0.0, -14.0, 0.0),
				1 | 2,
				[get_rid()],
			)
			var hit := space.intersect_ray(q)
			var snap_y := float(hit["position"].y) + 0.03 if not hit.is_empty() else _settle_world_pos.y + 0.03
			global_position = Vector3(_settle_world_pos.x, snap_y, _settle_world_pos.z)
			velocity = Vector3.ZERO
			_cam_yaw = _settle_yaw
			if _visual_root != null:
				_visual_root.rotation = Vector3(0.0, _settle_yaw, 0.0)
			_sync_camera()
			reset_physics_interpolation()
			if _cam_pivot != null:
				_cam_pivot.reset_physics_interpolation()
			if _camera != null:
				_camera.reset_physics_interpolation()
		return

	# Read horizontal input relative to orbit camera yaw
	var in_x := 0.0
	var in_z := 0.0
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		in_x += 1.0
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		in_x -= 1.0
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		in_z += 1.0
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		in_z -= 1.0

	var cam_basis := Basis(Vector3.UP, _cam_yaw)
	var move_dir := (cam_basis * Vector3(in_x, 0.0, in_z))
	move_dir.y = 0.0
	if move_dir.length_squared() > 0.001:
		move_dir = move_dir.normalized()

	var target_speed := JOG_SPEED_MS
	if Input.is_physical_key_pressed(KEY_SHIFT):
		target_speed = SPRINT_SPEED_MS
		_pace_label = "Esprintar"
	elif Input.is_physical_key_pressed(KEY_ALT) or _walk_toggled:
		target_speed = WALK_SPEED_MS
		_pace_label = "Caminar"
	else:
		_pace_label = "Trotar"

	var target_vel := move_dir * target_speed
	var horiz_vel := Vector3(velocity.x, 0.0, velocity.z)
	var rate := accel_rate if move_dir.length_squared() > 0.01 else decel_rate
	horiz_vel = horiz_vel.move_toward(target_vel, rate * delta)

	var was_on_floor := is_on_floor()
	if not was_on_floor:
		velocity.y -= 9.81 * delta
	elif Input.is_physical_key_pressed(KEY_SPACE):
		velocity.y = jump_speed
		was_on_floor = false
	else:
		velocity.y = 0.0

	velocity.x = horiz_vel.x
	velocity.z = horiz_vel.z

	var prev_pos := global_position
	move_and_slide()

	# Automatic curb step-up only from grounded movement, never while jumping.
	if was_on_floor and velocity.y <= 0.4 and horiz_vel.length_squared() > 0.04:
		var slid_xz := Vector2(global_position.x - prev_pos.x, global_position.z - prev_pos.z)
		var wanted_step := Vector3(horiz_vel.x * delta, 0.0, horiz_vel.z * delta)
		var blocked := slid_xz.length() < wanted_step.length() * 0.72
		if not blocked:
			for ci in range(get_slide_collision_count()):
				if get_slide_collision(ci).get_normal().y < 0.65:
					blocked = true
					break
		if blocked:
			_try_step_up(prev_pos, wanted_step, horiz_vel)

	# Compute ground slope ahead under pedestrian
	if is_on_floor():
		var fn := get_floor_normal()
		var f_horiz := Vector3(horiz_vel.x, 0.0, horiz_vel.z)
		if f_horiz.length_squared() > 0.02 and fn.y > 0.1:
			var f_dir := f_horiz.normalized()
			var tangent := (f_dir - fn * f_dir.dot(fn)).normalized()
			_slope_percent = clampf((tangent.y / maxf(Vector2(tangent.x, tangent.z).length(), 0.1)) * 100.0, -45.0, 45.0)
		else:
			_slope_percent = clampf(sqrt(maxf(0.0, 1.0 - fn.y * fn.y)) / maxf(fn.y, 0.15) * 100.0, 0.0, 45.0)

	_visual_y_smooth = move_toward(_visual_y_smooth, 0.0, maxf(absf(_visual_y_smooth) * 14.0, 1.2) * delta)
	_update_visual_anim(horiz_vel, delta)
	_sync_camera()


func _try_step_up(prev_pos: Vector3, step_xz: Vector3, horiz_vel: Vector3) -> void:
	var direction := step_xz.normalized()
	var capsule := _col_shape.shape as CapsuleShape3D
	var min_floor_normal := cos(floor_max_angle)
	var max_advance := capsule.radius + STEP_TREAD_PROBE + step_xz.length()
	var space := get_world_3d().direct_space_state
	# The capsule is already touching the curb before its centre reaches the
	# tread. Confirm a walkable top ahead, instead of accepting edge normals.
	var tread_xz := prev_pos + direction * max_advance
	var query := PhysicsRayQueryParameters3D.create(
		tread_xz + up_direction * (MAX_STEP_HEIGHT + safe_margin),
		tread_xz - up_direction * safe_margin,
		collision_mask, [get_rid()],
	)
	var tread := space.intersect_ray(query)
	if tread.is_empty() or tread.normal.dot(up_direction) < min_floor_normal:
		return
	var step_h: float = tread.position.y - prev_pos.y
	if step_h < MIN_STEP_HEIGHT or step_h > MAX_STEP_HEIGHT:
		return

	var start := global_transform
	start.origin = prev_pos
	# Sweep the whole capsule up and across. A wall, low ceiling, or another
	# obstacle cannot be bypassed just because the tread ray found a surface.
	var rise := up_direction * (step_h + safe_margin * 2.0)
	if test_move(start, rise):
		return
	var raised := start.translated(rise)
	var advance := direction * max_advance
	if test_move(raised, advance):
		return

	# Prefer the smallest landing that actually supports the capsule. Search
	# at most one radius beyond this frame's travel, and never snap down a gap.
	var landing := KinematicCollision3D.new()
	var down := -up_direction * (rise.length() + safe_margin * 2.0)
	for fraction: float in [0.0, 0.33, 0.66, 1.0]:
		var across := raised.translated(direction * lerpf(step_xz.length(), max_advance, fraction))
		if not test_move(across, down, landing):
			continue
		if landing.get_normal().dot(up_direction) < min_floor_normal:
			continue
		var end := across.origin + landing.get_travel()
		var gained := end.y - prev_pos.y
		if gained < MIN_STEP_HEIGHT or gained > MAX_STEP_HEIGHT + safe_margin:
			continue
		global_position = end
		velocity = horiz_vel
		apply_floor_snap()
		_visual_y_smooth = clampf(_visual_y_smooth - gained, -MAX_STEP_HEIGHT, 0.0)
		return

func _update_visual_anim(horiz_vel: Vector3, delta: float) -> void:
	if _visual_root == null:
		return
	_visual_root.position = Vector3(0.0, _visual_y_smooth, 0.0)
	var spd := horiz_vel.length()
	if spd > 0.15:
		var target_yaw := atan2(-horiz_vel.x, -horiz_vel.z)
		_visual_root.rotation.y = lerp_angle(_visual_root.rotation.y, target_yaw, clampf(12.0 * delta, 0.0, 1.0))
		_stride_phase += spd * 2.7 * delta
		var amp := clampf(spd / SPRINT_SPEED_MS, 0.15, 1.0) * 0.62
		var s := sin(_stride_phase) * amp
		if _leg_l != null:
			_leg_l.rotation.x = s
		if _leg_r != null:
			_leg_r.rotation.x = -s
		if _arm_l != null:
			_arm_l.rotation.x = -s * 0.75
		if _arm_r != null:
			_arm_r.rotation.x = s * 0.75
	else:
		for limb in [_leg_l, _leg_r, _arm_l, _arm_r]:
			if limb != null:
				limb.rotation.x = move_toward(limb.rotation.x, 0.0, 6.0 * delta)


func _sync_camera() -> void:
	if _cam_pivot == null or _camera == null:
		return
	var pivot := global_position + Vector3(0.0, camera_height_m + _visual_y_smooth, 0.0)
	_cam_pivot.global_position = pivot

	var rot_basis := Basis(Vector3.UP, _cam_yaw) * Basis(Vector3.RIGHT, _cam_pitch)
	var ideal_pos := pivot + rot_basis * Vector3(0.0, 0.0, camera_dist_m)
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(pivot, ideal_pos, 1 | 2 | 4, [get_rid()])
	var hit := space.intersect_ray(q)
	var dist := camera_dist_m
	if not hit.is_empty():
		dist = clampf(pivot.distance_to(hit["position"] as Vector3) - 0.25, 0.9, camera_dist_m)
	_camera.global_position = pivot + rot_basis * Vector3(0.0, 0.0, dist)
	_camera.look_at(pivot + Vector3(0.0, 0.08, 0.0), Vector3.UP)
