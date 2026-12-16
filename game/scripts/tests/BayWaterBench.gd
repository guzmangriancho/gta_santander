extends SceneTree
## Compare the previous water shader with current balanced and Lite ripple reach.
## BASE_WATER points to the previous shader source. BENCH_OUT is optional.

const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")
const WATER := preload("res://shaders/magdalena_foam.gdshader")
const SLOPE := preload("res://pilot_coastal_materials/santander-water-slopes.png")

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var out := OS.get_environment("BENCH_OUT")
	var viewport := SubViewport.new()
	viewport.size = Vector2i(768,432)
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(viewport)
	var env := WorldEnvironment.new()
	env.environment = DAYLIGHT.make_environment()
	viewport.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
	sun.light_energy = DAYLIGHT.SUN_ENERGY
	viewport.add_child(sun)
	var sea := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(44000,44000)
	sea.mesh = plane
	viewport.add_child(sea)
	var cam := Camera3D.new()
	cam.fov = 63.0
	cam.far = 6500.
	viewport.add_child(cam)
	cam.position = Vector3(-165.,7.6,149.)
	cam.look_at(Vector3(155.,-46.,1100.))
	cam.make_current()
	var old_shader := Shader.new()
	var baseline_code := FileAccess.get_file_as_string(OS.get_environment("BASE_WATER"))
	if baseline_code.is_empty():
		printerr("Set BASE_WATER to the previous shader source")
		quit(2)
		return
	old_shader.code = baseline_code
	var baseline := ShaderMaterial.new()
	baseline.shader = old_shader
	baseline.set_shader_parameter("sea_color",Color(.06,.25,.40))
	baseline.set_shader_parameter("foam_enabled",false)
	var normal := ShaderMaterial.new()
	normal.shader = WATER
	normal.set_shader_parameter("sea_color",Color(.058,.24,.315))
	normal.set_shader_parameter("foam_enabled",false)
	normal.set_shader_parameter("water_slopes",SLOPE)
	normal.set_shader_parameter("use_water_slopes",true)
	var lite := normal.duplicate() as ShaderMaterial
	lite.set_shader_parameter("water_lite",true)
	var settings := {"old":baseline,"new":normal,"lite":lite}
	var times := {"old":[],"new":[],"lite":[]}
	for key: String in ["old","new","lite","lite","new","old"]:
		sea.material_override=settings[key]
		for n in range(9):
			await RenderingServer.frame_post_draw
		var h:=Time.get_ticks_usec()
		for n in range(30):
			await RenderingServer.frame_post_draw
			var now:=Time.get_ticks_usec()
			times[key].append((now-h)/1000.0)
			h=now
		if not out.is_empty():
			var image:=viewport.get_texture().get_image()
			image.save_png(out.path_join(key+".png"))
	for key: String in times:
		var values:Array=times[key]
		values.sort()
		print("WATER BENCH ",key," p50 ms ",values[29]," p95 ms ",values[56]," mean ms ",float(values.reduce(func(a,b):return a+b,0.0))/values.size()," frames ",values.size())
	quit()
