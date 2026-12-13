class_name CarController
extends RigidBody3D

## GTA-inspired 4-wheel raycast vehicle with weight transfer, speed-sensitive steering,
## progressive handbrake drifting with counter-steer assist, brake lights, and skidmarks.

const WHEEL_LOCAL_POS: Array[Vector3] = [
	Vector3(-0.80, 0.36, -1.32),  # 0: Front Left
	Vector3(0.80, 0.36, -1.32),   # 1: Front Right
	Vector3(-0.80, 0.36, 1.32),   # 2: Rear Left
	Vector3(0.80, 0.36, 1.32),    # 3: Rear Right
]

@export var rest_length_m: float = 0.38
@export var wheel_radius_m: float = 0.33
@export var spring_stiffness_front: float = 46000.0
@export var spring_stiffness_rear: float = 43000.0
@export var damper_bump: float = 4600.0
@export var damper_rebound: float = 5200.0
@export var antiroll_front: float = 12000.0
@export var antiroll_rear: float = 10500.0

@export var max_engine_force_n: float = 13200.0
@export var max_brake_force_n: float = 19500.0
@export var top_speed_ms: float = 57.5          # ~207 km/h
@export var reverse_top_speed_ms: float = 11.0  # ~40 km/h

var skidmark_system: SkidmarkSystem

var _driving_active: bool = true
var _steer_angle: float = 0.0
var _rear_grip_mult: float = 2.45
var _prev_comp: Array[float] = [0.12, 0.12, 0.12, 0.12]
var _wheel_grounded: Array[bool] = [false, false, false, false]
var _wheel_roll_angle: Array[float] = [0.0, 0.0, 0.0, 0.0]

var _wheel_pivots: Array[Node3D] = []
var _wheel_spin_nodes: Array[Node3D] = []
var _brake_light_mat: StandardMaterial3D
var _reverse_light_mat: StandardMaterial3D

var _throttle_in: float = 0.0
var _brake_in: float = 0.0
var _steer_in: float = 0.0
var _handbrake_in: bool = false
var _is_braking_lights: bool = false
var _is_reversing: bool = false
var _is_drifting: bool = false
var _in_water: bool = false
var dry_tunnel_regions: Array[PackedVector2Array] = []
var _current_gear: String = "N"
var _gear_idx: int = 1
var _slope_percent: float = 0.0

var _settle_frames: int = 0
var _settle_world_pos: Vector3 = Vector3.ZERO
var _settle_yaw: float = 0.0


func _ready() -> void:
	mass = 1380.0
	continuous_cd = true
	can_sleep = false
	linear_damp = 0.04
	angular_damp = 0.12
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	# Athletic low CoM inside lower hull for believable body roll & brake dive without flipping
	center_of_mass = Vector3(0.0, 0.16, 0.04)

	collision_layer = 8
	collision_mask = 1 | 2 | 4

	_build_collision_shapes()
	_build_greybox_body_and_wheels()


func _build_collision_shapes() -> void:
	var hull_col := CollisionShape3D.new()
	hull_col.name = "HullCollision"
	var hull_box := BoxShape3D.new()
	hull_box.size = Vector3(1.74, 0.54, 4.10)
	hull_col.shape = hull_box
	hull_col.position = Vector3(0.0, 0.42, 0.0)
	add_child(hull_col)

	var cabin_col := CollisionShape3D.new()
	cabin_col.name = "CabinCollision"
	var cabin_box := BoxShape3D.new()
	cabin_box.size = Vector3(1.48, 0.46, 2.00)
	cabin_col.shape = cabin_box
	cabin_col.position = Vector3(0.0, 0.92, 0.18)
	add_child(cabin_col)


func _build_greybox_body_and_wheels() -> void:
	var body_root := Node3D.new()
	body_root.name = "VisualBody"
	add_child(body_root)

	var paint_mat := StandardMaterial3D.new()
	paint_mat.albedo_color = Color(0.84, 0.22, 0.18)
	paint_mat.roughness = 0.34
	paint_mat.metallic = 0.22

	var dark_trim := StandardMaterial3D.new()
	dark_trim.albedo_color = Color(0.14, 0.15, 0.17)
	dark_trim.roughness = 0.72

	var glass_mat := StandardMaterial3D.new()
	glass_mat.albedo_color = Color(0.10, 0.16, 0.22)
	glass_mat.roughness = 0.12
	glass_mat.metallic = 0.35

	var headlight_mat := StandardMaterial3D.new()
	headlight_mat.albedo_color = Color(1.0, 0.96, 0.82)
	headlight_mat.emission_enabled = true
	headlight_mat.emission = Color(1.0, 0.94, 0.76)
	headlight_mat.emission_energy_multiplier = 1.6

	_brake_light_mat = StandardMaterial3D.new()
	_brake_light_mat.albedo_color = Color(0.45, 0.05, 0.05)
	_brake_light_mat.emission_enabled = true
	_brake_light_mat.emission = Color(0.95, 0.08, 0.06)
	_brake_light_mat.emission_energy_multiplier = 0.25

	_reverse_light_mat = StandardMaterial3D.new()
	_reverse_light_mat.albedo_color = Color(0.75, 0.76, 0.78)
	_reverse_light_mat.emission_enabled = true
	_reverse_light_mat.emission = Color(1.0, 0.98, 0.92)
	_reverse_light_mat.emission_energy_multiplier = 0.0

	# Main lower body (4.20m long x 1.80m wide x 0.56m tall; roof reaches +1.45m over road)
	_add_box_part(body_root, "ChassisMain", Vector3(1.80, 0.54, 4.20), Vector3(0.0, 0.41, 0.0), paint_mat)
	_add_box_part(body_root, "FrontSplitter", Vector3(1.80, 0.12, 0.34), Vector3(0.0, 0.18, -1.96), dark_trim)
	_add_box_part(body_root, "RearDiffuser", Vector3(1.76, 0.14, 0.30), Vector3(0.0, 0.18, 1.98), dark_trim)
	_add_box_part(body_root, "CabinRoof", Vector3(1.52, 0.48, 2.04), Vector3(0.0, 0.91, 0.18), paint_mat)
	_add_box_part(body_root, "GlassBelt", Vector3(1.56, 0.34, 1.86), Vector3(0.0, 0.89, 0.18), glass_mat)
	_add_box_part(body_root, "RearSpoiler", Vector3(1.66, 0.08, 0.24), Vector3(0.0, 0.73, 1.96), dark_trim)

	# Headlights (front -Z)
	_add_box_part(body_root, "HeadlightL", Vector3(0.38, 0.12, 0.08), Vector3(-0.62, 0.44, -2.08), headlight_mat)
	_add_box_part(body_root, "HeadlightR", Vector3(0.38, 0.12, 0.08), Vector3(0.62, 0.44, -2.08), headlight_mat)

	# Brake lights & Reverse lights (rear +Z)
	_add_box_part(body_root, "BrakeLightL", Vector3(0.42, 0.14, 0.08), Vector3(-0.62, 0.48, 2.08), _brake_light_mat)
	_add_box_part(body_root, "BrakeLightR", Vector3(0.42, 0.14, 0.08), Vector3(0.62, 0.48, 2.08), _brake_light_mat)
	_add_box_part(body_root, "ReverseLightL", Vector3(0.18, 0.08, 0.08), Vector3(-0.30, 0.44, 2.08), _reverse_light_mat)
	_add_box_part(body_root, "ReverseLightR", Vector3(0.18, 0.08, 0.08), Vector3(0.30, 0.44, 2.08), _reverse_light_mat)

	# 4 independent wheels
	var tire_mat := StandardMaterial3D.new()
	tire_mat.albedo_color = Color(0.10, 0.10, 0.11)
	tire_mat.roughness = 0.85

	var rim_mat := StandardMaterial3D.new()
	rim_mat.albedo_color = Color(0.76, 0.78, 0.82)
	rim_mat.roughness = 0.30
	rim_mat.metallic = 0.75

	var tire_cyl := CylinderMesh.new()
	tire_cyl.top_radius = wheel_radius_m
	tire_cyl.bottom_radius = wheel_radius_m
	tire_cyl.height = 0.24
	tire_cyl.radial_segments = 16

	var spoke_box := BoxMesh.new()
	spoke_box.size = Vector3(0.25, 0.44, 0.08)

	_wheel_pivots.clear()
	_wheel_spin_nodes.clear()
	for i in range(4):
		var pivot := Node3D.new()
		pivot.name = "WheelPivot_%d" % i
		pivot.position = WHEEL_LOCAL_POS[i] - Vector3(0.0, rest_length_m * 0.68, 0.0)
		add_child(pivot)
		_wheel_pivots.append(pivot)

		var spin := Node3D.new()
		spin.name = "WheelSpin"
		pivot.add_child(spin)
		_wheel_spin_nodes.append(spin)

		var tire_mi := MeshInstance3D.new()
		tire_mi.mesh = tire_cyl
		tire_mi.rotation_degrees = Vector3(0.0, 0.0, 90.0)
		tire_mi.material_override = tire_mat
		spin.add_child(tire_mi)

		var spoke_mi := MeshInstance3D.new()
		spoke_mi.mesh = spoke_box
		spoke_mi.material_override = rim_mat
		spin.add_child(spoke_mi)


func _add_box_part(parent: Node3D, node_name: String, sz: Vector3, pos: Vector3, mat: Material) -> void:
	var bm := BoxMesh.new()
	bm.size = sz
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = bm
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)


func set_driving_active(active: bool) -> void:
	_driving_active = active
	if not active:
		_throttle_in = 0.0
		_brake_in = 0.0
		_steer_in = 0.0
		_handbrake_in = false
		_is_braking_lights = false
		_is_reversing = false
		_is_drifting = false
		_update_lights(false, false)
		for i in range(4):
			if skidmark_system != null:
				skidmark_system.break_wheel_trail(i)


func teleport_to(world_pos: Vector3, yaw_rad: float) -> void:
	freeze = true
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	global_position = world_pos + Vector3(0.0, 1.4, 0.0)
	global_rotation = Vector3(0.0, yaw_rad, 0.0)
	_steer_angle = 0.0
	_rear_grip_mult = 2.45
	for i in range(4):
		_prev_comp[i] = 0.12
		if skidmark_system != null:
			skidmark_system.break_wheel_trail(i)
	_settle_world_pos = world_pos
	_settle_yaw = yaw_rad
	_settle_frames = 2
	reset_physics_interpolation()


func reset_upright(fallback_pos: Vector3, fallback_yaw: float) -> void:
	if global_position.y < -0.5:
		teleport_to(fallback_pos, fallback_yaw)
	else:
		var fwd := -global_transform.basis.z
		var flat := Vector2(fwd.x, fwd.z)
		var yaw := fallback_yaw if flat.length_squared() < 0.01 else atan2(-flat.x, -flat.y)
		teleport_to(global_position, yaw)


func get_exit_position() -> Vector3:
	var space := get_world_3d().direct_space_state
	var excl: Array[RID] = [get_rid()]
	var candidates: Array[Vector3] = [
		global_transform.origin - global_transform.basis.x * 1.85,
		global_transform.origin + global_transform.basis.x * 1.85,
		global_transform.origin + global_transform.basis.z * 2.95,
		global_transform.origin + Vector3(0.0, 1.8, 0.0),
	]
	for cand in candidates:
		var q := PhysicsRayQueryParameters3D.create(cand + Vector3(0.0, 2.5, 0.0), cand + Vector3(0.0, -5.0, 0.0), 1 | 2, excl)
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			return (hit["position"] as Vector3) + Vector3(0.0, 0.06, 0.0)
	return global_position + Vector3(1.8, 0.4, 0.0)


func get_speed_kmh() -> float:
	return linear_velocity.length() * 3.6


func get_gear_label() -> String:
	return _current_gear


func get_slope_percent() -> float:
	return _slope_percent


func is_drifting() -> bool:
	return _is_drifting


func is_handbrake() -> bool:
	return _handbrake_in


func is_in_water() -> bool:
	return _in_water


func _physics_process(delta: float) -> void:
	if _settle_frames > 0:
		_settle_frames -= 1
		if _settle_frames == 0:
			var space := get_world_3d().direct_space_state
			var ray_from := _settle_world_pos + Vector3(0.0, 8.0, 0.0)
			var ray_to := _settle_world_pos + Vector3(0.0, -14.0, 0.0)
			var q := PhysicsRayQueryParameters3D.create(ray_from, ray_to, 1 | 2, [get_rid()])
			var hit := space.intersect_ray(q)
			var snap_y := float(hit["position"].y) + 0.56 if not hit.is_empty() else _settle_world_pos.y + 0.56
			global_position = Vector3(_settle_world_pos.x, snap_y, _settle_world_pos.z)
			global_rotation = Vector3(0.0, _settle_yaw, 0.0)
			linear_velocity = Vector3.ZERO
			angular_velocity = Vector3.ZERO
			freeze = false
			reset_physics_interpolation()
		return

	_read_inputs()
	var basis_car := global_transform.basis
	var fwd := -basis_car.z
	var right := basis_car.x
	var up := basis_car.y

	var speed := linear_velocity.length()
	var fwd_speed := linear_velocity.dot(fwd)
	var lat_speed := linear_velocity.dot(right)
	_in_water = global_position.y < -0.22 and not TunnelWater.contains(Vector2(global_position.x,global_position.z),dry_tunnel_regions)

	# Speed-sensitive steering curve + gentle keyboard counter-steer assist
	var speed_t := clampf((absf(fwd_speed) - 10.0) / 36.0, 0.0, 1.0)
	var max_steer := lerpf(0.50, 0.11, pow(speed_t, 0.72))  # ~28.6 deg urban -> ~6.3 deg @ 165+ km/h
	var steer_rate := 7.5 if absf(_steer_in) < 0.05 else lerpf(4.8, 2.2, speed_t)

	var target_steer := _steer_in * max_steer
	if _driving_active and fwd_speed > 6.5:
		var slip := atan2(lat_speed, maxf(absf(fwd_speed), 1.0))
		if absf(slip) > 0.10:
			var assist := clampf(-slip * (0.42 if _handbrake_in else 0.25), -0.35, 0.35)
			target_steer = clampf(target_steer + assist, -0.58, 0.58)

	_steer_angle = move_toward(_steer_angle, target_steer, steer_rate * delta)

	# High rail-like rear lateral grip in normal driving; Space triggers controlled drift
	var target_rear_grip := 0.62 if (_driving_active and _handbrake_in) else 2.45
	var grip_rate := 6.2 if _handbrake_in else 3.8
	_rear_grip_mult = move_toward(_rear_grip_mult, target_rear_grip, grip_rate * delta)

	# 1. Independent 4-wheel raycast suspension + anti-roll bars
	var space_state := get_world_3d().direct_space_state
	var ray_len := rest_length_m + wheel_radius_m
	var comps: Array[float] = [0.0, 0.0, 0.0, 0.0]
	var wheel_norms: Array[Vector3] = [Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP]
	var wheel_hits: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
	var base_loads: Array[float] = [0.0, 0.0, 0.0, 0.0]
	var grounded_cnt := 0

	var max_spring_cap := (mass * 9.81 / 4.0) * 3.1
	var excl: Array[RID] = [get_rid()]

	for i in range(4):
		var mount_world := global_transform * WHEEL_LOCAL_POS[i]
		var q := PhysicsRayQueryParameters3D.create(mount_world, mount_world - up * ray_len, 1 | 2, excl)
		var hit := space_state.intersect_ray(q)
		if hit.is_empty():
			_wheel_grounded[i] = false
			_prev_comp[i] = 0.0
			_update_wheel_visual(i, rest_length_m * 0.92, fwd_speed, delta)
			continue

		_wheel_grounded[i] = true
		grounded_cnt += 1
		var hit_pos: Vector3 = hit["position"]
		var hit_nrm: Vector3 = (hit["normal"] as Vector3).normalized()
		if hit_nrm.y < 0.15:
			hit_nrm = up
		wheel_hits[i] = hit_pos
		wheel_norms[i] = hit_nrm

		var dist_m := mount_world.distance_to(hit_pos)
		var spring_len := clampf(dist_m - wheel_radius_m, 0.02, rest_length_m)
		var comp := clampf(rest_length_m - spring_len, 0.0, rest_length_m)
		var vel_comp := clampf((comp - _prev_comp[i]) / maxf(delta, 0.001), -4.5, 4.5)
		_prev_comp[i] = comp
		comps[i] = comp

		var k_sp := spring_stiffness_front if i < 2 else spring_stiffness_rear
		var damp := (damper_bump if vel_comp >= 0.0 else damper_rebound) * vel_comp
		# Cosine weight softens sideways grazing spikes on 15cm curb edges
		var normal_align := clampf(up.dot(hit_nrm), 0.35, 1.0)
		var susp_f := clampf((k_sp * comp + damp) * normal_align, 0.0, max_spring_cap)
		base_loads[i] = susp_f

		_update_wheel_visual(i, spring_len, fwd_speed, delta)

	# Apply suspension + anti-roll forces
	var arb_f := (comps[0] - comps[1]) * antiroll_front
	var arb_r := (comps[2] - comps[3]) * antiroll_rear
	var arbs: Array[float] = [arb_f, -arb_f, arb_r, -arb_r]
	var total_loads: Array[float] = [0.0, 0.0, 0.0, 0.0]

	for i in range(4):
		if not _wheel_grounded[i]:
			continue
		var final_load := maxf(base_loads[i] + arbs[i], 0.0)
		total_loads[i] = final_load
		var mount_world := global_transform * WHEEL_LOCAL_POS[i]
		apply_force(up * final_load, mount_world - global_position)

	# 2. Compute longitudinal drive/brake command
	var drive_force_total := 0.0
	var brake_req := false
	var park_hold := not _driving_active
	_is_reversing = false

	if _driving_active:
		if _throttle_in > 0.01:
			var accel_scale := clampf(1.0 - pow(maxf(fwd_speed, 0.0) / top_speed_ms, 1.42), 0.0, 1.0)
			if fwd_speed < -0.5:
				drive_force_total = max_brake_force_n * _throttle_in
				brake_req = true
			else:
				drive_force_total = max_engine_force_n * _throttle_in * accel_scale
		elif _brake_in > 0.01:
			if fwd_speed > 1.3:
				drive_force_total = -max_brake_force_n * _brake_in
				brake_req = true
			else:
				_is_reversing = true
				var rev_scale := clampf(1.0 - absf(minf(fwd_speed, 0.0)) / reverse_top_speed_ms, 0.0, 1.0)
				drive_force_total = -max_engine_force_n * 0.56 * _brake_in * rev_scale

	_is_braking_lights = brake_req or (_handbrake_in and _driving_active and speed > 1.2)
	_update_lights(_is_braking_lights, _is_reversing)

	# Compute pitch/roll-aware lever point 0.24m below hub mount for clean roll without inside-wheel lift
	var weight_arm_offset := -up * 0.24
	var any_skid := false

	# 3. Per-wheel tire longitudinal & lateral forces
	if grounded_cnt > 0:
		var share_mass := mass / float(grounded_cnt)
		var avg_nrm := Vector3.ZERO
		for i in range(4):
			if not _wheel_grounded[i]:
				if skidmark_system != null:
					skidmark_system.break_wheel_trail(i)
				continue

			var hit_nrm: Vector3 = wheel_norms[i]
			avg_nrm += hit_nrm
			var normal_load := maxf(total_loads[i], (mass * 9.81) * 0.08)
			var is_front := i < 2

			var w_fwd := (fwd - hit_nrm * fwd.dot(hit_nrm)).normalized()
			var w_right := w_fwd.cross(hit_nrm).normalized()
			if is_front and absf(_steer_angle) > 0.0005:
				var steer_rot := Basis(hit_nrm, _steer_angle)
				w_fwd = (steer_rot * w_fwd).normalized()
				w_right = (steer_rot * w_right).normalized()

			var mount_world := global_transform * WHEEL_LOCAL_POS[i]
			var vel_hub := linear_velocity + angular_velocity.cross(mount_world - global_position)
			var v_road := vel_hub - hit_nrm * vel_hub.dot(hit_nrm)
			var v_long := v_road.dot(w_fwd)
			var v_lat := v_road.dot(w_right)

			# High lateral grip + cornering stiffness (rails on normal turns; progressive drift on handbrake)
			var mu_lat := 2.25 if is_front else _rear_grip_mult
			var load_sens := clampf(1.06 - 0.08 * (normal_load / 4000.0), 0.90, 1.06)
			var max_lat_f := mu_lat * load_sens * normal_load
			var desired_lat := -v_lat * maxf(13500.0, 3.6 * normal_load)
			var lat_arrest_cap := absf(v_lat) * share_mass * 0.88 / maxf(delta, 0.001)
			var lat_f := clampf(desired_lat, -max_lat_f, max_lat_f)
			lat_f = clampf(lat_f, -lat_arrest_cap, lat_arrest_cap)

			# Longitudinal force: 25% front / 75% rear drive split; 60/40 braking split; handbrake locks rear
			var long_f := 0.0
			var max_long_f := 1.42 * normal_load
			var long_arrest_cap := absf(v_long) * share_mass * 0.82 / maxf(delta, 0.001)

			if not is_front and _handbrake_in and _driving_active:
				long_f = clampf(-v_long * 9000.0, -max_long_f, max_long_f)
				long_f = clampf(long_f, -long_arrest_cap, long_arrest_cap)
			elif park_hold or (absf(drive_force_total) < 1.0 and absf(v_long) < 0.85 and _throttle_in < 0.01 and _brake_in < 0.01):
				long_f = clampf(-v_long * 6500.0, -max_long_f, max_long_f)
				long_f = clampf(long_f, -long_arrest_cap, long_arrest_cap)
			elif brake_req:
				var brk_share := 0.30 if is_front else 0.20
				long_f = clampf(-signf(v_long) * max_brake_force_n * brk_share * _brake_in, -max_long_f, max_long_f)
				long_f = clampf(long_f, -long_arrest_cap, long_arrest_cap)
			else:
				var drv_share := 0.125 if is_front else 0.375
				long_f = clampf(drive_force_total * drv_share, -max_long_f, max_long_f)
				# Gentle rolling resistance when coasting
				long_f -= v_long * 14.0

			var total_tire_f := w_fwd * long_f + w_right * lat_f
			var force_pos_world := mount_world + weight_arm_offset
			apply_force(total_tire_f, force_pos_world - global_position)

			# Only mark skid trails during intentional handbrake drift, emergency braking, or heavy lateral slip
			var slip_ratio := absf(v_lat) / maxf(speed, 1.0)
			var skidding := speed > 5.0 and (
				(not is_front and _handbrake_in)
				or (brake_req and absf(v_long) > 12.0 and _brake_in > 0.85)
				or (absf(v_lat) > 6.5 and speed > 10.0)
			)
			if skidding and skidmark_system != null:
				any_skid = true
				var intensity := clampf((slip_ratio * 1.4) + (0.35 if _handbrake_in else 0.0), 0.18, 0.70)
				skidmark_system.add_wheel_mark(i, wheel_hits[i], hit_nrm, right, intensity)
			elif skidmark_system != null:
				skidmark_system.break_wheel_trail(i)

		# Subtle yaw-rate stability control (ESP when not handbraking) & aerodynamic downforce
		if grounded_cnt >= 2:
			var surf_nrm := avg_nrm.normalized()
			_slope_percent = clampf((fwd.dot(Vector3.UP) / maxf(sqrt(maxf(0.05, 1.0 - fwd.y * fwd.y)), 0.15)) * 100.0, -45.0, 45.0)
			if speed > 0.5:
				var drag_mag := (0.34 * speed * speed + 95.0)
				if _in_water:
					drag_mag += 1400.0 * speed
				apply_central_force(-linear_velocity.normalized() * drag_mag)
				apply_central_force(-surf_nrm * (0.45 * speed * speed))
			var yaw_rate := angular_velocity.dot(up)
			if _handbrake_in and _driving_active and fwd_speed > 7.5 and absf(_steer_in) > 0.1:
				apply_torque(up * (_steer_in * minf(fwd_speed * 195.0, 4200.0)))
			elif _driving_active and absf(fwd_speed) > 2.5:
				var target_yaw_rate := clampf((fwd_speed * tan(_steer_angle)) / 2.64, -2.2, 2.2)
				var excess_yaw := yaw_rate - target_yaw_rate
				apply_torque(-up * (excess_yaw * 4200.0))
			if absf(yaw_rate) > 2.35:
				apply_torque(-up * (yaw_rate - signf(yaw_rate) * 2.35) * 3600.0)
	else:
		_slope_percent = clampf(fwd.y * 100.0, -45.0, 45.0)
		for i in range(4):
			if skidmark_system != null:
				skidmark_system.break_wheel_trail(i)

	_is_drifting = any_skid or (grounded_cnt >= 2 and speed > 8.0 and absf(lat_speed) > 6.0)
	_update_gearbox(fwd_speed)


func _read_inputs() -> void:
	if not _driving_active:
		_throttle_in = 0.0
		_brake_in = 0.0
		_steer_in = 0.0
		_handbrake_in = false
		return

	var t_in := 0.0
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		t_in = 1.0
	var b_in := 0.0
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		b_in = 1.0
	var s_in := 0.0
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		s_in += 1.0
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		s_in -= 1.0

	_throttle_in = t_in
	_brake_in = b_in
	_steer_in = s_in
	_handbrake_in = Input.is_physical_key_pressed(KEY_SPACE)


func _update_wheel_visual(idx: int, spring_len: float, fwd_speed: float, delta: float) -> void:
	if idx >= _wheel_pivots.size():
		return
	var pivot := _wheel_pivots[idx]
	pivot.position = WHEEL_LOCAL_POS[idx] - Vector3(0.0, spring_len, 0.0)
	if idx < 2:
		pivot.rotation = Vector3(0.0, _steer_angle, 0.0)
	if idx < _wheel_spin_nodes.size():
		_wheel_roll_angle[idx] = wrapf(_wheel_roll_angle[idx] - (fwd_speed * delta / wheel_radius_m), -PI, PI)
		_wheel_spin_nodes[idx].rotation = Vector3(_wheel_roll_angle[idx], 0.0, 0.0)


func _update_lights(brake_on: bool, rev_on: bool) -> void:
	if _brake_light_mat != null:
		_brake_light_mat.emission_energy_multiplier = 3.2 if brake_on else 0.25
	if _reverse_light_mat != null:
		_reverse_light_mat.emission_energy_multiplier = 2.4 if rev_on else 0.0


func _update_gearbox(fwd_speed: float) -> void:
	var kmh := fwd_speed * 3.6
	if kmh < -1.5 or (_is_reversing and kmh < 0.8):
		_current_gear = "R"
		_gear_idx = 0
		return
	if absf(kmh) < 1.2 and _throttle_in < 0.05:
		_current_gear = "N"
		_gear_idx = 1
		return

	var up_thresh: Array[float] = [0.0, 38.0, 74.0, 112.0, 148.0, 182.0]
	var g := maxi(_gear_idx, 1)
	while g < 6 and kmh > up_thresh[g]:
		g += 1
	while g > 1 and kmh < up_thresh[g - 1] - 6.0:
		g -= 1
	_gear_idx = g
	_current_gear = str(g)
