extends SceneTree
const Day = preload("res://scripts/world/SantanderDaylight.gd")
var wm: WorldManager
var cam: Camera3D
var shot: SubViewport
var stage: Node3D
var sun: DirectionalLight3D
var birds: Array = []
var out: String
var W := 432
var H := 768
var FPS := 30.0
var FOCUS := Vector3(-510,6,108)
func _initialize():
 call_deferred("setup")
func setup():
 var a = OS.get_cmdline_user_args()
 var take = a[0] if a.size() else "scout"
 out = OS.get_environment("SHOOT")
 if not OS.get_environment("W").is_empty():
  W=int(OS.get_environment("W")); H=int(W*16/9)
 if not OS.get_environment("FPS").is_empty(): FPS=float(OS.get_environment("FPS"))
 var warm=OS.get_environment("WARM")
 if warm=="CADIZ": FOCUS=Vector3(-585,7,212)
 elif warm=="PLAZA": FOCUS=Vector3(-418,7,-15)
 shot=SubViewport.new()
 shot.msaa_3d=Viewport.MSAA_DISABLED
 if RenderingServer.get_current_rendering_method()!="gl_compatibility": shot.screen_space_aa=Viewport.SCREEN_SPACE_AA_FXAA
 shot.size=Vector2i(160,288)
 shot.own_world_3d=true
 shot.use_occlusion_culling=false
 shot.render_target_update_mode=SubViewport.UPDATE_DISABLED
 root.add_child(shot)
 if OS.get_environment("PREWARM")=="1": RenderingServer.directional_shadow_atlas_set_size(1024,true)
 stage=Node3D.new(); shot.add_child(stage)
 wm=WorldManager.new(); stage.add_child(wm)
 wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"),0,false)
 wm._occlusion_enabled=false
 wm._near_radius=365.0 if OS.get_environment("TIGHT")!="1" else 205.0
 wm._mid_radius=480.0 if OS.get_environment("TIGHT")!="1" else 300.0
 wm._unload_radius=650.0
 wm._auto_facade_radius=440.0 if OS.get_environment("TIGHT")!="1" else 300.0
 var wide:=OS.get_environment("WIDE")
 wm._layer_flags["pois"]=false
 var world = WorldEnvironment.new()
 world.environment=Day.make_environment()
 if wide=="STREET": world.environment.fog_density=0.00037
 elif wide=="AIR": world.environment.fog_density=0.00010
 stage.add_child(world)
 sun=DirectionalLight3D.new()
 sun.rotation_degrees=Day.SUN_ROTATION; sun.light_energy=Day.SUN_ENERGY
 sun.shadow_enabled=true; sun.directional_shadow_max_distance=160.0
 stage.add_child(sun)
 cam=Camera3D.new()
 stage.add_child(cam); cam.make_current(); cam.keep_aspect=Camera3D.KEEP_HEIGHT
 var c=FOCUS
 wm.update_streaming(c,true)
 var clean:=0
 for i in range(2400):
  wm.update_streaming(c,false,Vector3.ZERO,Vector2(0.1,-0.9))
  await process_frame
  if i%10==9: await create_timer(.07).timeout
  clean=clean+1 if wm.get_pending_work()==0 else 0
  if clean>=12: break
 print("READY MS ",Time.get_ticks_msec(), " PENDING ",wm.get_pending_work())
 if wm.get_pending_work()!=0: quit(4);return
 shot.size=Vector2i(W,H)
 print(wm.get_stats())
 print("STREAM ",wm._loaded_chunks.size()," / ", wm.zone_interpreter.active_zones.filter(func(z): return str(z).contains("porticada") or str(z).contains("catedral") or str(z).contains("incendio")))
 if not wide.is_empty(): mount_horizon(wide)
 build_birds()
 print("RENDERER ",RenderingServer.get_current_rendering_method(), " GRASS ",wm._terrain_mat.get_shader_parameter("pereda_grass_enabled"))
 var groups = ["cadiz", "ascenso", "alto", "calvo", "plaza", "bronce", "catedral"] if take=="scout" else Array(take.split(","))
 for group in groups:
  var spec=group.split(":")
  var g=spec[0]
  DirAccess.make_dir_recursive_absolute(out.path_join(g))
  var start=int(a[1]) if a.size()>1 else 0
  var count=int(spec[1]) if spec.size()>1 else (int(a[2]) if a.size()>2 else 1)
  var full=int(a[3]) if a.size()>3 else count
  var stride=int(spec[2]) if spec.size()>2 else 1
  # Las piezas de fachada se sirven por celdas y 6 altas por pasada en juego.
  # En rodaje se montan todas de golpe en la cámara media y se fijan hasta el corte.
  pose(g,.5,float(full)*.5/FPS)
  var mounts:=0
  for ch in wm._loaded_chunks.values():
   var overlay=ch.get_node_or_null("ZoneOverlay")
   if overlay==null: continue
   overlay.set_process(false)
   if g in ["cadiz","calvo","plaza","soportales","portico","bronce","catedral"]:
    var no_frustum:Array[Plane]=[]
    overlay.update_facade_cells(cam.global_position,no_frustum if g in ["cadiz","calvo"] else cam.get_frustum(),10000)
    for cell in overlay._auto_cells+overlay._manual_cells:
     if cell["node"]!=null:
      cell["node"].visibility_range_end=0.0
      mounts+=1
   else:
    overlay.update_facade_cells(cam.global_position,cam.get_frustum(),0)
  print("FACADE_STATIC ",g," ",mounts)
  if OS.get_environment("SINGLE")=="1":
   start=(full-1)/2
   count=1
  for i in range(start,start+count,stride):
   if FileAccess.file_exists(out.path_join(g).path_join("%05d.jpg"%i)): continue
   pose(g, float(i)/max(1,full-1), i/FPS)
   var sea=wm._overview._sea_mi.material_override as ShaderMaterial
   sea.set_shader_parameter("frozen_phase",2.0+i/98.0)
   if i==start and OS.get_environment("PREWARM")=="1" and OS.get_environment("FAST_WARM")!="1":
    var sz:=shot.size
    shot.size=Vector2i(270,480)
    for w in range(2):
     shot.render_target_update_mode=SubViewport.UPDATE_ONCE
     await process_frame
     await RenderingServer.frame_post_draw
    shot.size=sz
    print("PREWARM ",g," ",Time.get_ticks_msec())
   shot.render_target_update_mode=SubViewport.UPDATE_ONCE
   await process_frame
   await RenderingServer.frame_post_draw
   var im=shot.get_texture().get_image()
   if i==start: print("FRAME0 MS ",Time.get_ticks_msec())
   im.save_jpg(out.path_join(g).path_join("%05d.jpg"%i),0.94)
  print("TAKE ",g," ",start,"–",start+count-1)
 quit()
func horizon_mesh(parent:Node3D, mesh:Mesh):
 if mesh==null: return
 var m:=MeshInstance3D.new()
 m.mesh=mesh
 m.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
 m.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
 parent.add_child(m)
func mount_horizon(mode:String):
 # Off-camera streaming budgets stay unchanged. Add the real Catastro
 # volume and road meshes as static scenery, without collisions, grass props,
 # any AI decals, or thousands of near-only facade instances.
 var bg:=Node3D.new(); bg.name="FondoCatastro"; stage.add_child(bg)
 var tiles:=0; var buildings:=0
 var max_d:=1150.0 if mode=="AIR" else 2250.0
 for key in wm._chunk_metas:
  if wm._loaded_chunks.has(key): continue
  var meta:Dictionary=wm._chunk_metas[key]
  var center:Vector2=wm._chunk_centers[key]
  var dist:=Vector2(FOCUS.x,FOCUS.z).distance_to(center)
  if dist>max_d: continue
  var folder:=wm._world_dir.path_join(meta["dir"])
  var anchor:=Node3D.new(); anchor.position=Vector3(center.x,0,center.y); bg.add_child(anchor)
  if meta.get("has_buildings_mesh",false):
   horizon_mesh(anchor,WorldDataLoader.load_buildings_mesh(folder.path_join("buildings_mesh.bin"),wm._bldg_mats))
   buildings+=int(meta.get("building_count",0))
  if mode=="AIR" and dist<930.0:
   if meta.get("has_terrain_mesh",false):
    var lod:=WorldDataLoader.load_terrain_mesh_lod_pair(folder.path_join("terrain_mesh.bin"),wm._shared_terrain_indices,wm._shared_terrain_indices_mid,wm._terrain_mat)
    horizon_mesh(anchor,lod.get("near") as ArrayMesh)
    wm._overview.set_chunk_loaded(key.x,key.y,true)
   if meta.get("has_roads_mesh",false):
    var roads:=WorldDataLoader.load_roads_meshes(folder.path_join("roads_mesh.bin"),wm._road_mat,wm._sidewalk_mat,wm._markings_mat)
    for k in roads: horizon_mesh(anchor,roads[k] as ArrayMesh)
   if meta.get("has_pedestrian_mesh",false):
    horizon_mesh(anchor,WorldDataLoader.load_pedestrian_mesh(folder.path_join("pedestrian_mesh.bin"),wm._ped_mat))
  tiles+=1
 wm._overview.flush_mask_texture()
 print("HORIZON_NATIVE ",mode," ",tiles," tiles / ",buildings," buildings")
func pose(g:String,u:float,t:float):
 var p: Vector3
 var q: Vector3
 var f:=61.0
 var ortho:=0.0
 match g:
  "cadiz":
   p=Vector3(-600,6.9,215.55).lerp(Vector3(-587,8.5,212.5),u)
   q=Vector3(-533,9.3,201.0)
  "ascenso":
   var i=clampi(int(t/0.57),0,2)
   var scale:float=[86.0,192.0,442.0][i]
   p=Vector3(-513,scale+18,192+0.08*scale)
   q=Vector3(-510,5,199)
   ortho=scale*(1.0+0.055*fmod(t,0.57)/0.57)
  "alto":
   p=Vector3(-489,694,234).lerp(Vector3(-508,694,230),u)
   q=Vector3(-485,5,189).lerp(Vector3(-511,5,190),u)
   ortho=775.0
  "descenso":
   var step=clampi(int(t/.36),0,2)
   var scales:Array[float]=[402.0,228.0,117.0]
   var levels:Array[float]=[418.0,240.0,128.0]
   var phase=fmod(t,.36)/.36
   ortho=scales[step]*(1.0-.10*smoothstep(0.,1.,phase))
   p=Vector3(-566.0+float(step)*1.8,levels[step],228.5-float(step)*7.8)
   q=Vector3(-556.0,6.0,195.0)
  "calvo":
   p=Vector3(-569.2,49.5,83.6).lerp(Vector3(-563.5,47.5,82.6),smoothstep(0.,1.,u)); q=Vector3(-472.0,5.6,56.0)
   f=61
  "plaza":
   p=Vector3(-403.6,15.8,13.1).lerp(Vector3(-409.15,13.7,5.0),smoothstep(0.,1.,u))
   q=Vector3(-425.0,11.7,-22.0).lerp(Vector3(-424.0,11.2,-24.0),u)
   f=68
  "soportales":
   p=Vector3(-427.0,7.9,-14.0).lerp(Vector3(-432.0,7.45,-17.5),smoothstep(0.,1.,u))
   q=Vector3(-439.0,8.6,-27.0)
   f=64
  "portico":
   p=Vector3(-425.5,9.15,-31.5).lerp(Vector3(-422.5,8.85,-28.6),smoothstep(0.,1.,u))
   q=Vector3(-404.3,8.8,-5.5)
   f=68
  "bronce":
   p=Vector3(-354.1,7.85,201.8).lerp(Vector3(-360.4,8.25,199.70),smoothstep(0.,1.,u))
   q=Vector3(-366.5,6.75,198.15).lerp(Vector3(-369.0,6.85,198.5),u)
   f=60
  "catedral":
   p=Vector3(-431,41,228).lerp(Vector3(-433,33,224),u)
   q=Vector3(-497,22,139)
   f=59
 if ortho>0:
  sun.shadow_enabled=false
  cam.set_orthogonal(ortho,1.0,2450.0)
 else:
  sun.shadow_enabled=OS.get_environment("SHADOWS")!="0"
  cam.set_perspective(f,0.70 if g=="calvo" else 0.30,2200.0 if g in ["cadiz","calvo"] else 1300.0)
 cam.position=p
 cam.look_at(q)
 cam.reset_physics_interpolation()
 for b in birds:
  b[0].visible=g in ["catedral","calvo","plaza","bronce"]
  if g=="bronce":
   b[0].position=Vector3(-375.0-0.46*t-b[3]*1.6,9.5+sin(t*.8+b[3])*.51+b[3]*.40,207.0-3.45*t+2.1*b[3])
  else:
   b[0].position=Vector3(-365-3.3*t-b[3],35+sin(t*0.8+b[3])*2.2-b[3]*0.4,41-2.5*t+b[3]*3.7)
  b[1].rotation.x=sin(t*9+b[3])*0.54
  b[2].rotation.x=-b[1].rotation.x
func build_birds():
 var white=StandardMaterial3D.new(); white.albedo_color=Color(0.87,0.9,0.87); white.cull_mode=BaseMaterial3D.CULL_DISABLED
 var dark=white.duplicate(); dark.albedo_color=Color(0.235,0.26,0.29)
 for i in range(5):
  var bird=Node3D.new(); stage.add_child(bird)
  var body=MeshInstance3D.new(); var sph=SphereMesh.new(); sph.radius=0.12; sph.height=0.24; body.mesh=sph
  body.scale=Vector3(2.4,.7,.6); body.material_override=white; bird.add_child(body)
  var tips=[]
  for j in [-1,1]:
   var arm=Node3D.new(); bird.add_child(arm); tips.append(arm)
   var surf=SurfaceTool.new(); surf.begin(Mesh.PRIMITIVE_TRIANGLES)
   for x in [Vector3(-.11,0,0),Vector3(-.25,0,j*.48),Vector3(.15,0,j*.27),Vector3(-.25,0,j*.48),Vector3(.025,0,j*.72),Vector3(.15,0,j*.27)]: surf.add_vertex(x)
   surf.generate_normals()
   var wing=MeshInstance3D.new(); wing.mesh=surf.commit(); wing.material_override=white; arm.add_child(wing)
  birds.append([bird,tips[0],tips[1],float(i)*2.05])
