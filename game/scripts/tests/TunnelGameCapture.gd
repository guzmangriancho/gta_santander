extends SceneTree
## Streams the native meshes and materials. Heavy POIs, canopy, automatic
## facade detail and shadows are off for the software-rendered review.
func _initialize() -> void: call_deferred("run")

func run() -> void:
	var views := {
		"pombo-este":[Vector3(1292.,30.,-640.),Vector3(1304.,32.4,-674.),Vector3(1290.,30.5,-631.),0.],
		"pombo-oeste":[Vector3(1014.,37.,-511.),Vector3(1000.,35.2,-508.),Vector3(1019.,33.4,-513.),0.],
		"sur":[Vector3(374.,23.,-459.),Vector3(362.,23.,-424.),Vector3(374.,23.,-459.),0.],
		"norte":[Vector3(617.,26.,-1046.),Vector3(633.,30.,-1085.),Vector3(617.,26.,-1046.),0.],
		"pombo-galeria":[Vector3(1288.,30.,-626.),Vector3(1291.4,30.,-625.4),Vector3(1269.3,30.,-592.),0.],
		"casimiro-interior":[Vector3(468.,18.,-698.),Vector3(468.,18.,-698.),Vector3(482,18,-735),0.],
	}
	var name := OS.get_cmdline_user_args()[0]
	var row: Array=views[name]
	var w:=WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=230.
	w._mid_radius=390.
	w._occlusion_enabled=false
	w._auto_facade_radius=0.
	w._layer_flags["canopy"]=false
	w._layer_flags["pois"]=false
	root.size=Vector2i(720,470)
	root.msaa_3d=Viewport.MSAA_DISABLED
	root.use_occlusion_culling=false
	w.update_streaming(row[0],true)
	var light:=DirectionalLight3D.new()
	root.add_child(light)
	light.rotation_degrees=Vector3(-55.,-40.,0.)
	light.light_energy=.9
	light.shadow_enabled=false
	var env:=WorldEnvironment.new()
	env.environment=Environment.new()
	env.environment.background_mode=Environment.BG_COLOR
	env.environment.background_color=Color(.59,.76,.91)
	env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color=Color(.87,.92,1.)
	env.environment.ambient_light_energy=.55
	root.add_child(env)
	var cam:=Camera3D.new()
	root.add_child(cam)
	cam.current=true
	cam.position=row[1]
	if row[3]>0.:
		cam.look_at(row[2],Vector3.FORWARD)
		cam.set_orthogonal(row[3],.1,850.)
	else:
		cam.look_at(row[2])
		cam.set_perspective(66.,.1,1800.)
	await process_frame
	await RenderingServer.frame_post_draw
	var save:=OS.get_environment("CAPTURE_DIR").path_join(name+".png")
	assert(root.get_texture().get_image().save_png(save)==OK)
	print("CAPTURE ",save)
	quit()
