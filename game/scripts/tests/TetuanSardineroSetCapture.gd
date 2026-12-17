extends SceneTree
const Set := preload("res://scripts/filming/TetuanSardineroSet.gd")
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var stage := Node3D.new();root.add_child(stage)
	var piece := Set.mount(stage)
	assert(piece!=null)
	assert(is_equal_approx(piece.global_transform.basis.x.length(),1.0))
	assert(root.find_child("TetuanPeriodTrack",true,false)==null)
	assert(root.find_child("WorldManager",true,false)==null)
	if DisplayServer.get_name() == "headless":
		stage.queue_free();await process_frame
		assert(root.find_child("TetuanSardineroSet",true,false)==null)
		print("PASS standalone set loads at 1:1, without rails or game world, and unloads")
		quit();return
	var sun:=DirectionalLight3D.new(); stage.add_child(sun)
	sun.rotation_degrees=Vector3(-58,42,0);sun.light_color=Color(.96,.91,.85)
	sun.light_energy=.74;sun.shadow_enabled=true;sun.directional_shadow_max_distance=35.
	var ambient:=WorldEnvironment.new();stage.add_child(ambient)
	var env:=Environment.new();ambient.environment=env;env.background_mode=Environment.BG_COLOR
	env.background_color=Color(.53,.68,.78);env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color=Color(.76,.81,.88);env.ambient_light_energy=.45
	var skyfill:=OmniLight3D.new();stage.add_child(skyfill);skyfill.position=Vector3(0,10.1,0)
	skyfill.omni_range=16.;skyfill.light_energy=.80;skyfill.light_color=Color(.88,.94,1.0)
	var cam:=Camera3D.new();stage.add_child(cam);cam.make_current();cam.far=70.;cam.near=.05
	var out:=OS.get_environment("CAPTURE_DIR")
	if out.is_empty():out=OS.get_user_data_dir().path_join("tetuan-pozo")
	DirAccess.make_dir_recursive_absolute(out)
	root.size=Vector2i(1180,820)
	var views: Array=[
		["portal",Vector3(.20,1.57,4.20),Vector3(0,4.36,-4.95),65.],
		["pozo",Vector3(3.40,14.9,5.75),Vector3(0,3.2,-1),55.],
		["galeria",Vector3(-.85,1.65,-4.00),Vector3(.1,3.5,4.7),67.],
		["anillo",Vector3(0,27.5,0),Vector3.ZERO,42.],
	]
	for v: Array in views:
		cam.position=v[1];cam.fov=v[3]
		cam.look_at(v[2],Vector3.FORWARD if v[0]=="anillo" else Vector3.UP)
		await process_frame;await RenderingServer.frame_post_draw
		var dest:=out.path_join("set-pozo-"+str(v[0])+".png")
		assert(root.get_texture().get_image().save_png(dest)==OK)
		print("saved ",v[0],": ",dest)
	quit()
