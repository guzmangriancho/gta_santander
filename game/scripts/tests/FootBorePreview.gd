extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var args:=OS.get_cmdline_user_args()
	root.size=Vector2i(780,500)
	var cameras: Dictionary={"oeste":[Vector3(994,36,-506.8),Vector3(1021,34,-513.5)],"este":[Vector3(1308,31.7,-684),Vector3(1292,29.8,-625)],"galeria":[Vector3(1281,30.3,-607),Vector3(1263,30.1,-586)],"interior":[Vector3(1088,33.1,-527),Vector3(1145,32.4,-538.4)]}
	cameras["este_cerca"]=[Vector3(1295,30.4,-635.8),Vector3(1286,30,-615.5)]
	var view: Array=cameras[args[0]]
	var isolate := args.size()>1
	var r:=WorldDataLoader.resolve_repo_path("data/processed/world")
	var spec: Dictionary=WorldDataLoader.load_json(r.path_join("../../../assets/mapa/zonas/tuneles/tetuan_pombo/objetos.json"))
	for item: Dictionary in spec.items:
		var location:=r.path_join("../../../assets/biblioteca/local/tuneles").path_join(item.id).path_join("estructura.glb")
		var doc:=GLTFDocument.new(); var state:=GLTFState.new(); assert(doc.append_from_file(location,state)==OK)
		var shell:=doc.generate_scene(state) as Node3D; root.add_child(shell); shell.position=Vector3(item.pos_xz[0],0.,item.pos_xz[1])
	for row: Array in [["c_31_12",1058.,-310.],["c_31_13",1058.,-810.],["c_32_13",1558.,-810.]]:
		if view[0].distance_to(Vector3(row[1],view[0].y,row[2]))>395.: continue
		var d:=r.path_join("chunks").path_join(row[0]); var ground_path:=d.path_join("terrain_contour.bin")
		if FileAccess.file_exists(ground_path):
			var f:=FileAccess.open(ground_path,FileAccess.READ); f.seek(8); var nv:=f.get_32(); var ni:=f.get_32()
			var vs:=f.get_buffer(nv*12).to_vector3_array(); var normals:=f.get_buffer(nv*12).to_vector3_array(); var ix:=f.get_buffer(ni*4).to_int32_array()
			var arr:=[]; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX]=vs;arr[Mesh.ARRAY_NORMAL]=normals;arr[Mesh.ARRAY_INDEX]=ix
			var m:=ArrayMesh.new();m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arr); var mat:=StandardMaterial3D.new();mat.albedo_color=Color(.37,.42,.36);mat.cull_mode=BaseMaterial3D.CULL_DISABLED;m.surface_set_material(0,mat); var mi:=MeshInstance3D.new();mi.mesh=m;root.add_child(mi);mi.position=Vector3(row[1],0.,row[2])
		if isolate: continue
		var f:=FileAccess.open(d.path_join("roads_mesh.bin"),FileAccess.READ);f.seek(12)
		for i in range(4):
			var nv:=f.get_32();var ni:=f.get_32(); var vs:=f.get_buffer(nv*12).to_vector3_array(); var norms:=f.get_buffer(nv*12).to_vector3_array();var cs:=f.get_buffer(nv*16).to_float32_array();var ix:=f.get_buffer(ni*4).to_int32_array()
			var cl:=PackedColorArray();cl.resize(nv);for j in range(nv): cl[j]=Color(cs[j*4],cs[j*4+1],cs[j*4+2],cs[j*4+3])
			var arr:=[];arr.resize(Mesh.ARRAY_MAX);arr[Mesh.ARRAY_VERTEX]=vs;arr[Mesh.ARRAY_NORMAL]=norms;arr[Mesh.ARRAY_INDEX]=ix;arr[Mesh.ARRAY_COLOR]=cl
			var m:=ArrayMesh.new();m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arr);var mat:=StandardMaterial3D.new();mat.vertex_color_use_as_albedo=true;m.surface_set_material(0,mat);var mi:=MeshInstance3D.new();mi.mesh=m;root.add_child(mi);mi.position=Vector3(row[1],0.,row[2])
		f=FileAccess.open(d.path_join("pedestrian_mesh.bin"),FileAccess.READ);f.seek(12)
		for i in range(1):
			var nv:=f.get_32();var ni:=f.get_32(); var vs:=f.get_buffer(nv*12).to_vector3_array(); var norms:=f.get_buffer(nv*12).to_vector3_array();var cs:=f.get_buffer(nv*16).to_float32_array();var ix:=f.get_buffer(ni*4).to_int32_array()
			var cl:=PackedColorArray();cl.resize(nv);for j in range(nv): cl[j]=Color(cs[j*4],cs[j*4+1],cs[j*4+2],cs[j*4+3])
			var arr:=[];arr.resize(Mesh.ARRAY_MAX);arr[Mesh.ARRAY_VERTEX]=vs;arr[Mesh.ARRAY_NORMAL]=norms;arr[Mesh.ARRAY_INDEX]=ix;arr[Mesh.ARRAY_COLOR]=cl
			var m:=ArrayMesh.new();m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arr);var mat:=StandardMaterial3D.new();mat.vertex_color_use_as_albedo=true;m.surface_set_material(0,mat);var mi:=MeshInstance3D.new();mi.mesh=m;root.add_child(mi);mi.position=Vector3(row[1],0.,row[2])
	var sun:=DirectionalLight3D.new(); root.add_child(sun); sun.rotation_degrees=Vector3(-53,-40,0); sun.light_energy=.8; sun.shadow_enabled=false
	var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR; env.environment.background_color=Color(.62,.75,.87); env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(.83,.86,.90);env.environment.ambient_light_energy=.51;root.add_child(env)
	var cam:=Camera3D.new();root.add_child(cam);cam.current=true;cam.position=view[0];cam.look_at(view[1]);cam.set_perspective(64.,.08,1400.)
	await process_frame
	await RenderingServer.frame_post_draw
	var p:=OS.get_environment("CAPTURE_DIR").path_join("tetuan-pombo-"+args[0]+("-aislado" if isolate else "")+".png"); assert(root.get_texture().get_image().save_png(p)==OK); print("CAPTURE ",p);quit()
