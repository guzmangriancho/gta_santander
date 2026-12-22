extends SceneTree
## Private opening, with the native overview mesh and the original stepped zoom camera family.
const Day:=preload("res://scripts/world/SantanderDaylight.gd")
var vp:SubViewport
var stage:Node3D
func _initialize() -> void:call_deferred("run")
func tint(s:String) -> StandardMaterial3D:
	var m:=StandardMaterial3D.new();m.albedo_color=Color.html(s);m.roughness=.86;return m
func add_model(m:Mesh, at:Vector3) -> void:
	if m:
		var part:=MeshInstance3D.new();part.mesh=m;stage.add_child(part);part.position=at
func run() -> void:
	vp=SubViewport.new();vp.size=Vector2i(810,1440);vp.own_world_3d=true;vp.render_target_update_mode=SubViewport.UPDATE_DISABLED;root.add_child(vp)
	stage=Node3D.new();vp.add_child(stage)
	var world_dir:=WorldDataLoader.resolve_repo_path("data/processed/world")
	var idx:Dictionary=WorldDataLoader.load_json(world_dir.path_join("world_index.json"))
	var side:=tint("b6ada0");var asphalt:=tint("746e69")
	var mm:Dictionary=WorldDataLoader.load_json(world_dir.path_join("overview_terrain_meta.json"))
	var native:=WorldDataLoader.load_terrain_mesh(world_dir.path_join("overview_terrain.bin"),WorldDataLoader.build_grid_indices(mm.grid_w,mm.grid_h))
	var terrain:=ShaderMaterial.new();var shader:=Shader.new();shader.code="""
shader_type spatial;
render_mode diffuse_burley,specular_disabled;
uniform sampler2D turf:source_color,filter_linear_mipmap,repeat_enable;
uniform bool hide_over_native;
varying vec3 wp;
varying float slope;
void vertex(){wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;slope=clamp(1.-NORMAL.y,0.,1.);}
void fragment(){
  if (hide_over_native && ((abs(wp.x+442.)<249.94&&abs(wp.z-190.)<249.94)||(abs(wp.x+442.)<249.94&&abs(wp.z+310.)<249.94)||(abs(wp.x-1058.)<249.94&&abs(wp.z+810.)<249.94)||(abs(wp.x-1058.)<249.94&&abs(wp.z+310.)<249.94))) {discard;}
  vec3 sample_color=texture(turf,wp.xz*.033).rgb;
  vec3 land=mix(vec3(.20,.32,.12),sample_color,.25);
  float moisture=sin(wp.x*.003)*sin(wp.z*.004);
  land*=.83+.18*moisture;
  vec3 rock=vec3(.36,.32,.25);
  vec3 sand=vec3(.56,.46,.32);
  ALBEDO=mix(mix(land,rock,smoothstep(.12,.51,slope)),sand,1.-smoothstep(1.6,8.4,wp.y));
  ROUGHNESS=.94;
}
""";terrain.shader=shader;terrain.set_shader_parameter("turf",OverviewTerrain._load_pereda_grass())
	if native==null:quit(5);return
	terrain.set_shader_parameter("hide_over_native",true);native.surface_set_material(0,terrain);add_model(native,Vector3.ZERO)
	var sea:=PlaneMesh.new();sea.size=Vector2(42000,40000);sea.material=tint("2b677d");add_model(sea,Vector3(0,-.12,0))
	var ground_shader:=terrain.duplicate() as ShaderMaterial;ground_shader.set_shader_parameter("hide_over_native",false)
	var markings:=tint("f1e7d0")
	var groups:Array[Material]=[]
	for c:String in ["c0af9a","c3bab0","af7e65","908b81","b5a285","a9a094","cfbd9f","a39b8e","a7a3a0","8e8781","98745f","73787b"]:groups.append(tint(c))
	var selected:=OS.get_environment("CHUNKS")
	if selected.is_empty():selected="c_28_11,c_28_12,c_29_11,c_29_12,c_30_12,c_30_13,c_31_12,c_31_13,c_32_12,c_32_13,c_28_13,c_29_13,c_28_14,c_29_14,c_30_14,c_31_14"
	for c:Dictionary in idx.chunks:
		if not selected.split(",").has(c.id):continue
		var path:=world_dir.path_join(c.dir).path_join("buildings_mesh.bin")
		if not FileAccess.file_exists(path):continue
		var pos:=Vector3(c.center_world_xz[0],0,c.center_world_xz[1]);var m:=WorldDataLoader.load_buildings_mesh(path,groups)
		add_model(m,pos)
		if c.id in ["c_28_11","c_28_12","c_31_12","c_31_13"]:
			var d:=world_dir.path_join(c.dir)
			var real_ground:=WorldDataLoader.load_terrain_mesh(d.path_join("terrain_mesh.bin"),WorldDataLoader.build_grid_indices(101,101),ground_shader)
			add_model(real_ground,pos)
		var rd:=world_dir.path_join(c.dir)
		if FileAccess.file_exists(rd.path_join("roads_mesh.bin")):
			var r:=WorldDataLoader.load_roads_meshes(rd.path_join("roads_mesh.bin"),asphalt,side,markings)
			for rm in r.values():
				if rm is Mesh:add_model(rm,pos+Vector3(0,.07,0))
			add_model(WorldDataLoader.load_pedestrian_mesh(rd.path_join("pedestrian_mesh.bin"),side),pos+Vector3(0,.06,0))
	var doc:=GLTFDocument.new();var state:=GLTFState.new()
	var refuge:=WorldDataLoader.resolve_repo_path("assets/biblioteca/local/centro/principe_refugio/modelos/principe_refugio.glb")
	if FileAccess.file_exists(refuge) and doc.append_from_file(refuge,state)==OK:
		var building:=doc.generate_scene(state) as Node3D;stage.add_child(building);building.position=Vector3(-365.4,0,-35.23)
	print("EP26 AERIAL native overview ", mm.grid_w,"x",mm.grid_h," renderer=",RenderingServer.get_current_rendering_method())
	var e:=WorldEnvironment.new();e.environment=Day.make_environment();stage.add_child(e)
	var sun:=DirectionalLight3D.new();sun.rotation_degrees=Day.SUN_ROTATION;sun.light_energy=Day.SUN_ENERGY;sun.shadow_enabled=false;stage.add_child(sun)
	var camera:=Camera3D.new();camera.near=3;camera.far=11500;camera.fov=67;stage.add_child(camera);camera.make_current()
	var out:=OS.get_environment("CAPTURE_DIR");DirAccess.make_dir_recursive_absolute(out)
	var ref:=Vector3(-365.4,3.4,-35.23)
	var mir:=Vector3(1121.0,57.47,-609.0)
	# Heights and offsets are the Grúa v3 capture family. k1 is shared.
	var aims:Array=[
		["k1",Vector3(272,1110,212),Vector3(355,20,-301)],
		["ref_k2",ref+Vector3(-30,230,108),ref],
		["ref_k3",ref+Vector3(-14,102,61),ref],
		["ref_k4",ref+Vector3(2,42,27),ref+Vector3.UP],
		["mir_k2",mir+Vector3(-34,230,-110),mir],
		["mir_k3",mir+Vector3(-18,80,-42),mir],
		["mir_k4",mir+Vector3(-7,34,30),mir+Vector3.UP]]
	vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	for a:Array in aims:
		camera.position=a[1];camera.look_at(a[2]);await process_frame;await RenderingServer.frame_post_draw
		await process_frame;await RenderingServer.frame_post_draw
		var img:=vp.get_texture().get_image();print(a[0],"=",img.save_png(out.path_join(a[0]+".png")))
	quit()
