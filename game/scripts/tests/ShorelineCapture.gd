extends SceneTree

const SITES := {
	"banaperros": [Vector2(-2695,-2268), 160., Vector2(-2675,-2250), Vector2(-2681,-2262), Vector2(-2665,-2246)],
	"rosamunda": [Vector2(-2550,-2440), 175., Vector2(-2535,-2397), Vector2(-2551,-2402), Vector2(-2524,-2403)],
	"somo": [Vector2(5170,440), 285., Vector2(5140,491), Vector2(5168,458), Vector2(5170,483)],
	"sardinero": [Vector2(1580,-1210), 210., Vector2(1580,-1205), Vector2(1605,-1184), Vector2(1596,-1188)],
}

func _initialize() -> void:
	call_deferred("run")

func save(path: String) -> void:
	if DisplayServer.get_name() == "headless": return
	RenderingServer.render_loop_enabled = true
	await process_frame
	await RenderingServer.frame_post_draw
	assert(root.get_texture().get_image().save_png(path) == OK)
	print("CAPTURE ", path)
	RenderingServer.render_loop_enabled = false

func ground(p: Vector2) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p.x, 60., p.y), Vector3(p.x, -12., p.y), 1))

func run() -> void:
	var key := OS.get_cmdline_user_args()[0]
	var output := OS.get_environment("CAPTURE_DIR").path_join(key)
	var entry: Array = SITES[key]
	var center: Vector2 = entry[0]
	var start: Vector2 = entry[2]
	var look: Vector2 = entry[3]
	var target: Vector2 = entry[4]
	root.size = Vector2i(960,640)
	RenderingServer.render_loop_enabled = false
	var world: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(world)
	world.set_process(false)
	world.hud.set_debug_visible(false)
	world.hud.hide()
	world._map.hide()
	world._sun.shadow_enabled = false
	world._sun.light_energy = .82
	root.msaa_3d = Viewport.MSAA_DISABLED
	var wm := world._world_mgr
	wm._near_radius = 360.
	wm._mid_radius = 520.
	wm._unload_radius = 1100.
	wm._occlusion_enabled = false
	wm._auto_facade_radius = 0.
	wm._layer_flags["pois"] = false
	wm._layer_flags["canopy"] = false
	wm._layer_flags["auto_facades"] = false
	root.use_occlusion_culling = false
	var focus := Vector3(center.x, 5., center.y)
	wm.update_streaming(focus, true)
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	var overhead := Camera3D.new()
	world.add_child(overhead)
	overhead.position = focus + Vector3.UP * 230.
	overhead.set_orthogonal(entry[1], .1, 650.)
	overhead.look_at(focus,Vector3.FORWARD)
	overhead.make_current()
	for i in range(3): await physics_frame
	await save(output+"-arriba.png")
	var surface := ground(start)
	assert(not surface.is_empty())
	world._apply_mode(WorldRoot.ControlMode.MODE_PEDESTRIAN)
	var player := world._pedestrian
	var aim := (look-start).normalized()
	player.teleport_to(Vector3(start.x,surface.position.y+.02,start.y),atan2(-aim.x,-aim.y))
	player._cam_pitch = -.32
	player.get_camera().far = 670.
	player._walk_toggled = true
	for i in range(14): await physics_frame
	print("STAND ",key," ",player.position," floor=",player.is_on_floor())
	await save(output+"-peaton.png")
	var start3 := player.global_position
	var path := (target-start).normalized()
	var yaw := atan2(-path.x,-path.y)
	player._cam_yaw = yaw
	var key_event := InputEventKey.new()
	key_event.physical_keycode = KEY_W
	key_event.pressed = true
	Input.parse_input_event(key_event)
	Input.flush_buffered_events()
	for i in range(860):
		await physics_frame
		if Vector2(player.global_position.x-start3.x,player.global_position.z-start3.z).length() >= 9.5: break
	key_event = InputEventKey.new()
	key_event.physical_keycode = KEY_W
	Input.parse_input_event(key_event)
	Input.flush_buffered_events()
	for i in range(4): await physics_frame
	var d := Vector2(player.global_position.x-start3.x,player.global_position.z-start3.z).length()
	print("WALK ",key," distance=",d," floor=",player.is_on_floor())
	quit(0 if d>=9.0 and player.is_on_floor() else 2)
