class_name WorldRoot
extends Node3D

## Root coordinator for the continuous 1:1 Santander + Somo open-world playable PoC 4.

enum ControlMode {
	MODE_CAR,
	MODE_PEDESTRIAN,
	MODE_FREEFLY,
}

const Sardinero := preload("res://scripts/world/SardineroStadium.gd")

const TELEPORT_SPOTS: Array[Dictionary] = [
	{"name": "[1] Paseo de Pereda / Centro", "pos": Vector3(68.5, 4.01, 16.1), "dir": Vector2(7.23, -0.89)},
	{"name": "[2] Plaza de Cañadío", "pos": Vector3(-27.7, 6.15, -158.1), "dir": Vector2(-5.54, -4.71)},
	{"name": "[3] El Sardinero / Plaza de Italia", "pos": Vector3(1533.7, 9.01, -1110.3), "dir": Vector2(-4.58, -4.57)},
	{"name": "[4] Pista Aeropuerto de Parayas", "pos": Vector3(-2574.4, 3.75, 3489.7), "dir": Vector2(2169.92, 820.13)},
	{"name": "[5] Somo / El Puntal", "pos": Vector3(4415.6, 4.06, 906.1), "dir": Vector2(7.21, -1.51)},
	{"name": "[6] Mortera / Pielagos", "pos": Vector3(-10460.0, 70.0, 1796.0), "dir": Vector2(0.86, -0.5)},
	{"name": "[7] Campos de Sport de El Sardinero", "pos": Vector3(570.0, 8.65, -1543.5), "dir": Vector2(0.36147, 0.93238)},
	{"name": "[8] Jardines de Piquío", "pos": Vector3(1368.6, 15.4, -1265.5), "dir": Vector2(0.68, -0.73)},
	{"name": "[9] Gran Casino / Plaza de Italia", "pos": Vector3(1514.9, 9.9, -1139.3), "dir": Vector2(-0.25, 0.97)},
	{"name": "[0] Palacio de la Magdalena", "pos": Vector3(2827.0, 38.0, -738.0), "dir": Vector2(0.0, -1.0)},
]

const QUALITY_PRESETS: Array[Dictionary] = [
	{
		"name": "Equilibrado",
		"near": 900.0,
		"mid": 1850.0,
		"unload": 2200.0,
		"auto": 950.0,
		"auto_unload": 1150.0,
		"occ": 650.0,
		"shadow_street": 320.0,
		"shadow_air": 850.0,
		"detail_scale": 1.0,
		"lod_px": 2.0,
		"msaa": Viewport.MSAA_2X,
		"fxaa": Viewport.SCREEN_SPACE_AA_FXAA,
	},
	{
		"name": "Distancia corta",
		"near": 520.0,
		"mid": 900.0,
		"unload": 1120.0,
		"auto": 460.0,
		"auto_unload": 620.0,
		"occ": 460.0,
		"shadow_street": 200.0,
		"shadow_air": 550.0,
		"detail_scale": 0.72,
		"lod_px": 3.5,
		"msaa": Viewport.MSAA_DISABLED,
		"fxaa": Viewport.SCREEN_SPACE_AA_FXAA,
	},
	{
		"name": "Alto / Lejano",
		"near": 1250.0,
		"mid": 2500.0,
		"unload": 2900.0,
		"auto": 1250.0,
		"auto_unload": 1500.0,
		"occ": 850.0,
		"shadow_street": 450.0,
		"shadow_air": 1100.0,
		"detail_scale": 1.25,
		"lod_px": 1.2,
		"msaa": Viewport.MSAA_2X,
		"fxaa": Viewport.SCREEN_SPACE_AA_FXAA,
	},
]

@onready var camera: FreeFlyCamera = $FreeFlyCamera
@onready var hud: DebugHUD = $DebugHUD

var _world_mgr: WorldManager
var _sun: DirectionalLight3D
var _skidmarks: SkidmarkSystem
var _car: CarController
var _chase_camera: ChaseCamera
var _pedestrian: PedestrianController
var _quality_idx: int = 0
var _occlusion_on: bool = true
var graphics_settings: GraphicsSettings
var progressive_start := false

var _mode: ControlMode = ControlMode.MODE_CAR
var _prev_ground_mode: ControlMode = ControlMode.MODE_CAR
var _last_spot_idx: int = 0
var _last_preset: String = TELEPORT_SPOTS[0]["name"]

var _hud_timer: float = 0.0
var _cached_street: String = "Paseo de Pereda"
var _cached_poi: Dictionary = {}
var _notice_text: String = ""
var _notice_timer: float = 0.0
var _inspector_active: bool = false
var _inspected_data: Dictionary = {}
var _map: GameMap
var _pause_menu: PauseMenu
var _perf_probe: PerformanceProbe
var _perf_text := ""
var _loaded_texture_mode := 0
var _loaded_terrain_mode := 0


func _ready() -> void:
	if graphics_settings == null:
		graphics_settings = GraphicsSettings.load_saved()
	_quality_idx = int(graphics_settings.values[0])
	_loaded_texture_mode = int(graphics_settings.values[3])
	_loaded_terrain_mode = int(graphics_settings.values[4])
	_setup_environment()

	_world_mgr = WorldManager.new()
	_world_mgr.name = "WorldManager"
	add_child(_world_mgr)

	var world_dir := WorldDataLoader.resolve_repo_path("data/processed/world")
	_world_mgr.initialize(world_dir, graphics_settings.texture_max_size(), graphics_settings.values[4] == 1)

	_skidmarks = SkidmarkSystem.new()
	_skidmarks.name = "SkidmarkSystem"
	add_child(_skidmarks)

	_car = CarController.new()
	_car.dry_tunnel_regions = TunnelWater.load_regions(world_dir)
	_car.name = "PlayerCar"
	_car.skidmark_system = _skidmarks
	add_child(_car)

	_chase_camera = ChaseCamera.new()
	_chase_camera.name = "ChaseCamera"
	_chase_camera.target = _car
	add_child(_chase_camera)

	_pedestrian = PedestrianController.new()
	_pedestrian.name = "PlayerPedestrian"
	add_child(_pedestrian)

	_apply_mode(ControlMode.MODE_CAR)
	_apply_quality_preset(_quality_idx)

	_map = GameMap.new()
	_map.name = "GameMap"
	add_child(_map)
	_map.teleport_requested.connect(_teleport_to_map_point)
	_map.open_changed.connect(func(_open: bool): reset_performance_frame_clock())
	_pause_menu = PauseMenu.new()
	_pause_menu.name = "PauseMenu"
	_pause_menu.world = self
	add_child(_pause_menu)
	var vp := get_viewport()
	if vp != null:
		vp.use_occlusion_culling = _occlusion_on
	jump_to_spot(0, progressive_start)


func _process(delta: float) -> void:
	if _world_mgr == null:
		return

	if _perf_probe != null:
		_perf_probe.observe(_world_mgr)
	var focus_pos := _get_focus_position()
	var focus_vel := _get_focus_velocity()
	var cam_fwd_xz := Vector2.ZERO
	var active_cam := _get_active_camera()
	if active_cam != null:
		var f3 := -active_cam.global_transform.basis.z
		cam_fwd_xz = Vector2(f3.x, f3.z)
	_world_mgr.update_streaming(focus_pos, false, focus_vel, cam_fwd_xz)

	if _map != null:
		var cam_f3 := -active_cam.global_transform.basis.z if active_cam != null else Vector3.FORWARD
		var body_f3 := cam_f3
		if _mode == ControlMode.MODE_CAR:
			body_f3 = -_car.global_transform.basis.z
		var map_street := _cached_street if _mode != ControlMode.MODE_FREEFLY else ""
		if map_street == "Fuera de calzada":
			map_street = ""
		_map.update_player(focus_pos, body_f3, cam_f3, focus_vel.length() * 3.6, map_street)

	if _sun != null:
		var target_shadow := _shadow_distance(_mode == ControlMode.MODE_FREEFLY and focus_pos.y > 80.0)
		if absf(_sun.directional_shadow_max_distance - target_shadow) > 1.0:
			_sun.directional_shadow_max_distance = lerpf(_sun.directional_shadow_max_distance, target_shadow, clampf(delta * 4.0, 0.0, 1.0))

	if _notice_timer > 0.0:
		_notice_timer -= delta
		if _notice_timer <= 0.0:
			_notice_text = ""

	_hud_timer += delta
	if _hud_timer >= 0.08:
		_hud_timer = 0.0
		_world_mgr.update_proximity_poi_labels(focus_pos)
		_cached_street = _world_mgr.find_current_street(focus_pos)
		_cached_poi = _world_mgr.find_nearest_poi(focus_pos, 20.0)
		if _inspector_active:
			_inspected_data = AssetInspector.inspect_from_camera(_get_active_camera(), _world_mgr)
		else:
			_inspected_data = {}
		_refresh_hud()


func _unhandled_input(event: InputEvent) -> void:
	if _world_mgr == null:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var ek := event as InputEventKey
		match ek.keycode:
			KEY_H:
				set_performance_debug(not is_performance_debug_enabled())
			KEY_1:
				jump_to_spot(0)
			KEY_2:
				jump_to_spot(1)
			KEY_3:
				jump_to_spot(2)
			KEY_4:
				jump_to_spot(3)
			KEY_5:
				jump_to_spot(4)
			KEY_6:
				jump_to_spot(5)
			KEY_7:
				jump_to_spot(6)
				if ek.shift_pressed:
					_apply_mode(ControlMode.MODE_PEDESTRIAN)
					var d := Sardinero.PITCH_HEADING
					_pedestrian.teleport_to(Sardinero.PITCH_ENTRY, atan2(-d.x, -d.y))
					_set_notice("Campos de Sport: césped", 2.0)
			KEY_8:
				jump_to_spot(7)
				if ek.shift_pressed:
					_apply_mode(ControlMode.MODE_PEDESTRIAN)
					var d8 := Vector2(0.61458, -0.78885)
					_pedestrian.teleport_to(Vector3(1389.65, 16.0, -1269.88), atan2(-d8.x, -d8.y))
					_set_notice("Jardines de Piquío", 2.0)
			KEY_9:
				jump_to_spot(8)
				if ek.shift_pressed:
					_apply_mode(ControlMode.MODE_PEDESTRIAN)
					var d9 := Vector2(-0.19, 0.98)
					_pedestrian.teleport_to(Vector3(1500.0, 10.0, -1100.0), atan2(-d9.x, -d9.y))
					_set_notice("Plaza de Italia", 2.0)
			KEY_0:
				jump_to_spot(9)
				if ek.shift_pressed:
					_apply_mode(ControlMode.MODE_PEDESTRIAN)
					var d0 := Vector2(0.0, -1.0)
					_pedestrian.teleport_to(Vector3(2827.0, 37.9, -740.0), atan2(-d0.x, -d0.y))
					_set_notice("Palacio de la Magdalena", 2.0)
			KEY_F:
				_toggle_enter_exit_car()
			KEY_TAB:
				_toggle_freefly()
			KEY_R:
				_handle_reset_key()
			KEY_F1:
				_world_mgr.toggle_layer("buildings")
				_refresh_hud()
			KEY_F2:
				_world_mgr.toggle_layer("roads")
				_refresh_hud()
			KEY_F3:
				_world_mgr.toggle_layer("pedestrian")
				_refresh_hud()
			KEY_F4:
				_world_mgr.toggle_layer("pois")
				_refresh_hud()
			KEY_F5:
				_handle_hot_reload()
			KEY_F6:
				_inspector_active = not _inspector_active
				if not _inspector_active:
					_inspected_data = {}
					_set_notice("Inspector [F6] desactivado", 1.5)
				else:
					_inspected_data = AssetInspector.inspect_from_camera(_get_active_camera(), _world_mgr)
					_set_notice("Inspector [F6] activado · apunta y pulsa [K] para copiar JSON", 2.5)
				_refresh_hud()
			KEY_K:
				if _inspector_active and not _inspected_data.is_empty():
					var snippet := AssetInspector.build_clipboard_snippet(_inspected_data)
					DisplayServer.clipboard_set(snippet)
					_set_notice("Snippet JSON copiado al portapapeles (%s)" % str(_inspected_data.get("kind", "")), 2.5)
					_refresh_hud()
			KEY_F7:
				var af_on := _world_mgr.toggle_layer("auto_facades")
				_set_notice("Fachadas auto [F7]: %s" % ("ON" if af_on else "OFF"), 1.5)
				_refresh_hud()
			KEY_F8:
				_quality_idx = (_quality_idx + 1) % QUALITY_PRESETS.size()
				_apply_quality_preset(_quality_idx)
				var q_cfg: Dictionary = QUALITY_PRESETS[_quality_idx]
				_set_notice("Distancia [F8]: %s" % str(q_cfg["name"]), 2.0)
				_refresh_hud()
			KEY_F9:
				_occlusion_on = not _occlusion_on
				var vp_occ := get_viewport()
				if vp_occ != null:
					vp_occ.use_occlusion_culling = _occlusion_on
				_world_mgr.set_occlusion_enabled(_occlusion_on)
				_set_notice("Oclusion [F9]: %s" % ("ON" if _occlusion_on else "OFF"), 1.8)
				_refresh_hud()
			KEY_O:
				_world_mgr.toggle_layer("overview")
				_refresh_hud()
			KEY_L:
				_world_mgr.toggle_layer("debug_logic")
				_refresh_hud()


func jump_to_spot(idx: int, startup: bool = false) -> void:
	if idx < 0 or idx >= TELEPORT_SPOTS.size():
		return
	_last_spot_idx = idx
	var spot := TELEPORT_SPOTS[idx]
	_last_preset = str(spot["name"])
	var pos: Vector3 = spot["pos"]
	var dir2: Vector2 = spot["dir"]
	var yaw := atan2(-dir2.x, -dir2.y)
	var fwd3 := Vector3(dir2.x, 0.0, dir2.y).normalized()

	if _world_mgr != null:
		_world_mgr.update_streaming(pos, true, Vector3.ZERO, Vector2.ZERO, startup)

	if _mode == ControlMode.MODE_CAR:
		_car.teleport_to(pos, yaw)
		_chase_camera.snap_behind_target()
	elif _mode == ControlMode.MODE_PEDESTRIAN:
		_pedestrian.teleport_to(pos, yaw)
		_car.teleport_to(pos - fwd3 * 6.0, yaw)
	else:
		_car.teleport_to(pos, yaw)
		if camera != null:
			camera.focus_on(pos, pos - fwd3 * 120.0 + Vector3(0.0, 95.0, 0.0))

	if _world_mgr != null:
		var fpos := _get_focus_position()
		_world_mgr.update_proximity_poi_labels(fpos)
		_cached_street = _world_mgr.find_current_street(fpos)
		_cached_poi = _world_mgr.find_nearest_poi(fpos, 20.0)
	_set_notice("Teletransportado a %s" % _last_preset, 2.0)
	_refresh_hud()


func _toggle_enter_exit_car() -> void:
	if _mode == ControlMode.MODE_FREEFLY:
		_exit_freefly_at_camera()
		_refresh_hud()
		return

	if _mode == ControlMode.MODE_CAR:
		var exit_pos := _car.get_exit_position()
		var fwd := -_car.global_transform.basis.z
		var car_yaw := atan2(-fwd.x, -fwd.z)
		_car.set_driving_active(false)
		_apply_mode(ControlMode.MODE_PEDESTRIAN)
		_pedestrian.teleport_to(exit_pos, car_yaw)
		_set_notice("Has bajado del coche (pulsa [F] cerca para volver a subir)", 2.5)
	elif _mode == ControlMode.MODE_PEDESTRIAN:
		var dist := _pedestrian.global_position.distance_to(_car.global_position)
		if dist <= 7.5:
			_apply_mode(ControlMode.MODE_CAR)
			_chase_camera.snap_behind_target()
			_set_notice("Al volante", 1.5)
		else:
			_set_notice("Coche a %.1f m (acercate a <7.5 m o pulsa [R] para traerlo)" % dist, 2.5)
	_refresh_hud()


func _toggle_freefly() -> void:
	if _mode == ControlMode.MODE_FREEFLY:
		_exit_freefly_at_camera()
		_set_notice("Vuelta a control en tierra", 1.6)
	else:
		_prev_ground_mode = _mode
		var target_pos := _car.global_position if _mode == ControlMode.MODE_CAR else _pedestrian.global_position
		var fwd := -_car.global_transform.basis.z if _mode == ControlMode.MODE_CAR else Vector3(0.0, 0.0, -1.0)
		var horiz_fwd := Vector3(fwd.x, 0.0, fwd.z).normalized()
		if horiz_fwd.length_squared() < 0.01:
			horiz_fwd = Vector3(0.0, 0.0, -1.0)
		_apply_mode(ControlMode.MODE_FREEFLY)
		if camera != null:
			camera.focus_on(target_pos, target_pos - horiz_fwd * 65.0 + Vector3(0.0, 42.0, 0.0))
		_set_notice("Cámara libre aérea ([Tab] para volver)", 2.0)
	_refresh_hud()


func _exit_freefly_at_camera() -> void:
	var target_mode := _prev_ground_mode
	if camera != null and _world_mgr != null:
		var spawn: Vector3 = _world_mgr.find_spawn_point(camera.global_position)
		var yaw := camera.global_rotation.y
		_apply_mode(target_mode)
		if target_mode == ControlMode.MODE_CAR:
			_car.teleport_to(spawn, yaw)
			_chase_camera.snap_behind_target()
		else:
			_pedestrian.teleport_to(spawn, yaw)
		return
	_apply_mode(target_mode)


## Loading-screen helper: outstanding streaming jobs (+1 while the map data loads).
func set_loading_input_blocked(blocked: bool) -> void:
	if _car != null:
		_car.set_driving_active(not blocked and _mode == ControlMode.MODE_CAR)


func is_spawn_ready() -> bool:
	if _world_mgr == null or _car == null:
		return false
	return _world_mgr.is_start_area_ready(TELEPORT_SPOTS[0]["pos"])


func get_pending_work() -> int:
	var n := _world_mgr.get_pending_work() if _world_mgr != null else 1
	if _map == null or not _map.is_loaded():
		n += 1
	return n


func _teleport_to_map_point(xz: Vector2) -> void:
	var target := Vector3(xz.x, 0.0, xz.y)
	_world_mgr.update_streaming(target, true, Vector3.ZERO)
	var spawn: Vector3 = _world_mgr.find_spawn_point(target)
	var cam := _get_active_camera()
	var yaw := cam.global_rotation.y if cam != null else 0.0
	match _mode:
		ControlMode.MODE_CAR:
			_car.teleport_to(spawn, yaw)
			_chase_camera.snap_behind_target()
		ControlMode.MODE_PEDESTRIAN:
			_pedestrian.teleport_to(spawn, yaw)
		_:
			if camera != null:
				var fwd := Vector3(-sin(yaw), 0.0, -cos(yaw))
				camera.focus_on(spawn, spawn - fwd * 60.0 + Vector3(0.0, 45.0, 0.0))
	_cached_street = _world_mgr.find_current_street(spawn)
	var where := _cached_street if _cached_street != "Fuera de calzada" else "punto del mapa"
	_set_notice("Teletransportado a %s" % where, 2.0)
	_refresh_hud()


func _handle_reset_key() -> void:
	var spot := TELEPORT_SPOTS[_last_spot_idx]
	var dir2: Vector2 = spot["dir"]
	var fallback_yaw := atan2(-dir2.x, -dir2.y)
	if _mode == ControlMode.MODE_CAR:
		_car.reset_upright(spot["pos"], fallback_yaw)
		_chase_camera.snap_behind_target()
		_set_notice("Vehículo reiniciado", 1.8)
	elif _mode == ControlMode.MODE_PEDESTRIAN:
		var p_cam := _pedestrian.get_camera()
		var look_dir := -p_cam.global_transform.basis.z if p_cam != null else Vector3(0.0, 0.0, -1.0)
		var f2 := Vector2(look_dir.x, look_dir.z).normalized()
		if f2.length_squared() < 0.01:
			f2 = Vector2(0.0, -1.0)
		var yaw := atan2(-f2.x, -f2.y)
		var spawn_pos := _pedestrian.global_position + Vector3(f2.x, 0.0, f2.y) * 3.8
		_car.teleport_to(spawn_pos, yaw)
		_set_notice("Coche traído frente al peatón", 2.0)
	_refresh_hud()


func _apply_mode(new_mode: ControlMode) -> void:
	_mode = new_mode
	if new_mode != ControlMode.MODE_FREEFLY:
		_prev_ground_mode = new_mode

	var is_car := (new_mode == ControlMode.MODE_CAR)
	var is_ped := (new_mode == ControlMode.MODE_PEDESTRIAN)
	var is_fly := (new_mode == ControlMode.MODE_FREEFLY)

	_car.set_driving_active(is_car)
	_chase_camera.set_camera_active(is_car)
	_pedestrian.set_active(is_ped)
	if camera != null:
		camera.set_camera_active(is_fly)


func _get_focus_position() -> Vector3:
	match _mode:
		ControlMode.MODE_CAR:
			return _car.global_position
		ControlMode.MODE_PEDESTRIAN:
			return _pedestrian.global_position
		_:
			return camera.global_position if camera != null else Vector3.ZERO


func _get_focus_velocity() -> Vector3:
	match _mode:
		ControlMode.MODE_CAR:
			return _car.linear_velocity
		ControlMode.MODE_PEDESTRIAN:
			return _pedestrian.velocity
		_:
			return Vector3.ZERO


func _set_notice(msg: String, duration_s: float) -> void:
	_notice_text = msg
	_notice_timer = duration_s


func _setup_environment() -> void:
	_sun = DirectionalLight3D.new()
	_sun.name = "SunLight"
	_sun.rotation_degrees = Vector3(-48.0, -35.0, 0.0)
	_sun.light_energy = 1.35
	_sun.shadow_enabled = true
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	_sun.directional_shadow_max_distance = 320.0
	_sun.directional_shadow_split_1 = 0.08
	_sun.directional_shadow_split_2 = 0.22
	_sun.directional_shadow_split_3 = 0.50
	_sun.directional_shadow_fade_start = 0.78
	_sun.directional_shadow_blend_splits = false
	add_child(_sun)

	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.28, 0.52, 0.82)
	sky_mat.sky_horizon_color = Color(0.68, 0.80, 0.90)
	sky_mat.ground_bottom_color = Color(0.18, 0.25, 0.30)
	var sky := Sky.new()
	sky.sky_material = sky_mat

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.65
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.fog_enabled = true
	env.fog_light_color = Color(0.72, 0.82, 0.90)
	env.fog_density = 0.000045
	env.fog_sky_affect = 0.15

	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	add_child(we)


func is_game_map_open() -> bool:
	return _map != null and _map.is_open()


func graphics_options_for_pause() -> Array:
	var values := graphics_settings.values.duplicate()
	values[0] = _quality_idx
	return values


func apply_graphics_from_pause(settings: GraphicsSettings) -> void:
	graphics_settings = settings
	_quality_idx = int(graphics_settings.values[0])
	_apply_quality_preset(_quality_idx)


func has_pending_graphics_reload() -> bool:
	return int(graphics_settings.values[3]) != _loaded_texture_mode or int(graphics_settings.values[4]) != _loaded_terrain_mode


func is_performance_debug_enabled() -> bool:
	return _perf_probe != null


func reset_performance_frame_clock() -> void:
	if _perf_probe != null:
		_perf_probe.reset_clock()


func set_performance_debug(enabled: bool) -> void:
	if enabled == is_performance_debug_enabled():
		return
	_perf_probe = PerformanceProbe.new() if enabled else null
	_perf_text = "Midiendo rendimiento..." if enabled else ""
	_world_mgr.stream_debug = enabled
	hud.set_debug_visible(enabled)
	_refresh_hud()


func _refresh_hud() -> void:
	if hud == null or _world_mgr == null:
		return

	var mode_str := "Coche"
	var speed_kmh := 0.0
	var gear_or_pace := "N"
	var slope_pct := 0.0
	if _mode == ControlMode.MODE_CAR:
		mode_str = "Coche"
		speed_kmh = _car.get_speed_kmh()
		gear_or_pace = _car.get_gear_label()
		slope_pct = _car.get_slope_percent()
	elif _mode == ControlMode.MODE_PEDESTRIAN:
		mode_str = "Peatón"
		speed_kmh = _pedestrian.get_speed_kmh()
		gear_or_pace = _pedestrian.get_pace_label()
		slope_pct = _pedestrian.get_slope_percent()
	else:
		mode_str = "Cámara libre"
		speed_kmh = (camera.base_speed * 3.6) if camera != null else 0.0
		gear_or_pace = "Libre"

	if _perf_probe != null:
		var refreshed := _perf_probe.refresh_if_due(_world_mgr, get_viewport())
		if not refreshed.is_empty():
			_perf_text = refreshed
	var tele := {
		"mode": mode_str,
		"performance_text": _perf_text,
		"speed_kmh": speed_kmh,
		"gear_or_pace": gear_or_pace,
		"street": _cached_street,
		"slope_pct": slope_pct,
		"nearest_poi": _cached_poi,
		"drifting": _car.is_drifting() if _mode == ControlMode.MODE_CAR else false,
		"handbrake": _car.is_handbrake() if _mode == ControlMode.MODE_CAR else false,
		"in_water": _car.is_in_water() if _mode == ControlMode.MODE_CAR else false,
		"notice": _notice_text,
		"inspector_active": _inspector_active,
		"inspector_data": _inspected_data,
	}
	hud.update_hud(_world_mgr.get_stats(), _world_mgr.get_layer_flags(), tele, _last_preset)


func _handle_hot_reload() -> void:
	if _world_mgr == null:
		return
	var stats := _world_mgr.reload_asset_zones()
	_set_notice(
		"Hot-Reload [F5]: %d zonas, %d reglas (%d chunks + %d auto presets en %.1f ms)" % [
			int(stats.get("zones", 0)),
			int(stats.get("rules", 0)),
			int(stats.get("chunks_rebuilt", 0)),
			int(stats.get("auto_presets", 0)),
			float(stats.get("reload_ms", 0.0)),
		],
		3.2
	)
	_refresh_hud()


func _apply_quality_preset(idx: int) -> void:
	var q_cfg: Dictionary = QUALITY_PRESETS[clampi(idx, 0, QUALITY_PRESETS.size() - 1)]
	if _world_mgr != null:
		_world_mgr.apply_quality_preset(q_cfg)
	var vp := get_viewport()
	if vp != null:
		vp.scaling_3d_scale = GraphicsSettings.SCALES[graphics_settings.values[1]]
		vp.msaa_3d = int(q_cfg["msaa"]) as Viewport.MSAA
		if RenderingServer.get_current_rendering_method() != "gl_compatibility":
			vp.screen_space_aa = int(q_cfg["fxaa"]) as Viewport.ScreenSpaceAA
		if "mesh_lod_threshold" in vp:
			vp.set("mesh_lod_threshold", float(q_cfg["lod_px"]))
	if _sun != null:
		var fpos := _get_focus_position()
		var use_air := (_mode == ControlMode.MODE_FREEFLY and fpos.y > 80.0)
		var mode: int = graphics_settings.values[2]
		_sun.shadow_enabled = mode != 2
		_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if mode == 1 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
		_sun.directional_shadow_max_distance = _shadow_distance(use_air)


func _shadow_distance(air: bool) -> float:
	if graphics_settings.values[2] == 1:
		return 420.0 if air else 165.0
	var preset := QUALITY_PRESETS[_quality_idx]
	return float(preset["shadow_air"] if air else preset["shadow_street"])


func _get_active_camera() -> Camera3D:
	match _mode:
		ControlMode.MODE_CAR:
			return _chase_camera
		ControlMode.MODE_PEDESTRIAN:
			return _pedestrian.get_camera()
		_:
			return camera
