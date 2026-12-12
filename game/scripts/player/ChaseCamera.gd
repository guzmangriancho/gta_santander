class_name ChaseCamera
extends Camera3D

## Dynamic GTA-style third-person vehicle camera with speed-scaled FOV,
## turn inertia, free mouse orbit, auto-recenter, and obstacle raycast pullback.

@export var follow_distance_m: float = 6.2
@export var follow_height_m: float = 1.65
@export var base_fov: float = 66.0
@export var max_speed_fov: float = 82.0
@export var mouse_sensitivity: float = 0.0028

var target: CarController

var _follow_yaw: float = 0.0
var _orbit_yaw_offset: float = 0.0
var _orbit_pitch: float = -0.20
var _time_since_mouse: float = 5.0
var _rmb_dragging: bool = false
var _smoothed_dist: float = 6.2
var _pivot_pos: Vector3 = Vector3.ZERO


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_ON
	near = 0.25
	far = 10500.0
	fov = base_fov


func snap_behind_target() -> void:
	if target == null:
		return
	var fwd := -target.global_transform.basis.z
	var flat := Vector2(fwd.x, fwd.z)
	if flat.length_squared() > 0.001:
		_follow_yaw = atan2(-flat.x, -flat.y)
	_orbit_yaw_offset = 0.0
	_orbit_pitch = -0.20
	_time_since_mouse = 5.0
	_smoothed_dist = follow_distance_m
	_pivot_pos = target.global_position + Vector3(0.0, follow_height_m, 0.0)
	_apply_transform(1.0, true)
	reset_physics_interpolation()


func set_camera_active(active: bool) -> void:
	current = active
	if not active:
		_rmb_dragging = false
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
			_orbit_yaw_offset = wrapf(_orbit_yaw_offset - mm.relative.x * mouse_sensitivity, -PI, PI)
			_orbit_pitch = clampf(_orbit_pitch - mm.relative.y * mouse_sensitivity, -0.70, 0.35)
			_time_since_mouse = 0.0


func _physics_process(delta: float) -> void:
	if not current or target == null:
		return

	_time_since_mouse += delta

	var vel := target.linear_velocity
	var speed := vel.length()
	var fwd := -target.global_transform.basis.z
	var flat_car := Vector2(fwd.x, fwd.z)
	var car_yaw := _follow_yaw
	if flat_car.length_squared() > 0.001:
		car_yaw = atan2(-flat_car.x, -flat_car.y)

	# Blend travel direction softly into follow heading when moving forward for natural turn lag
	var desired_yaw := car_yaw
	if speed > 3.5 and vel.dot(fwd) > 1.0:
		var v_flat := Vector2(vel.x, vel.z)
		if v_flat.length_squared() > 0.25:
			var vel_yaw := atan2(-v_flat.x, -v_flat.y)
			desired_yaw = lerp_angle(car_yaw, vel_yaw, 0.35)

	var lag_rate := lerpf(4.5, 7.2, clampf(speed / 40.0, 0.0, 1.0))
	_follow_yaw = lerp_angle(_follow_yaw, desired_yaw, 1.0 - exp(-lag_rate * delta))

	# Auto-recenter mouse orbit after 1.6s idle while driving
	if _time_since_mouse > 1.6 and speed > 2.5 and not _rmb_dragging:
		_orbit_yaw_offset = lerp_angle(_orbit_yaw_offset, 0.0, 1.0 - exp(-3.2 * delta))
		_orbit_pitch = lerpf(_orbit_pitch, -0.20, 1.0 - exp(-2.6 * delta))

	# Speed-based FOV boost + subtle speed pullout
	var spd_t := clampf((speed - 4.0) / 50.0, 0.0, 1.0)
	var target_fov := lerpf(base_fov, max_speed_fov, pow(spd_t, 0.90))
	fov = lerpf(fov, target_fov, 1.0 - exp(-5.0 * delta))

	var target_pivot := target.global_position + Vector3(0.0, follow_height_m, 0.0)
	_pivot_pos = _pivot_pos.lerp(target_pivot, 1.0 - exp(-22.0 * delta))
	_apply_transform(delta, false)


func _apply_transform(delta: float, snap_immediate: bool = false) -> void:
	if target == null:
		return
	var speed := target.linear_velocity.length()
	var spd_t := clampf(speed / 50.0, 0.0, 1.0)
	var wanted_dist := follow_distance_m + 1.05 * spd_t

	var cam_yaw := _follow_yaw + _orbit_yaw_offset
	var rot_basis := Basis(Vector3.UP, cam_yaw) * Basis(Vector3.RIGHT, _orbit_pitch)
	var offset_vec := rot_basis * Vector3(0.0, 0.0, wanted_dist)
	var ideal_pos := _pivot_pos + offset_vec

	# Pull camera forward if obstructed by terrain or buildings (physics tick safe!)
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(_pivot_pos, ideal_pos, 1 | 2 | 4, [target.get_rid()])
	var hit := space.intersect_ray(q)
	var clipped_dist := wanted_dist
	if not hit.is_empty():
		clipped_dist = clampf(_pivot_pos.distance_to(hit["position"] as Vector3) - 0.35, 1.5, wanted_dist)

	if snap_immediate:
		_smoothed_dist = clipped_dist
	else:
		_smoothed_dist = lerpf(_smoothed_dist, clipped_dist, 1.0 - exp(-18.0 * delta))
	var final_pos := _pivot_pos + rot_basis * Vector3(0.0, 0.0, _smoothed_dist)
	global_position = final_pos
	look_at(_pivot_pos + Vector3(0.0, 0.15, 0.0), Vector3.UP)
