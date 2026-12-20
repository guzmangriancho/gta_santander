extends SceneTree
const Cuts=preload("res://scripts/tests/GamazoCuts.gd")
const Shore=preload("res://scripts/tests/GamazoShore.gd")
const Decor=preload("res://scripts/tests/GamazoSet.gd")
const Day=preload("res://scripts/world/SantanderDaylight.gd")
var wm: WorldManager
var stage: Node3D
var shot: SubViewport
var camera: Camera3D
var sun: DirectionalLight3D
var output_dir: String
var world_env: WorldEnvironment
var decor: Node3D
var cuts:RefCounted
var shore:Node3D
var sea_historic:ShaderMaterial
const FIRE=Vector3(-369.35,3.4,198.45)
var skyline: Node3D
var facades: Node3D
func _initialize() -> void:
 call_deferred("run")
func run() -> void:
 var a:=OS.get_cmdline_user_args()
 var mode:=a[0] if a.size()>0 else "scout"
 output_dir=OS.get_environment("OUT")
 DirAccess.make_dir_recursive_absolute(output_dir)
 shot=SubViewport.new()
 var w:=int(OS.get_environment("W")) if not OS.get_environment("W").is_empty() else 432
 shot.size=Vector2i(w,roundi(w*16.0/9.0))
 shot.render_target_update_mode=SubViewport.UPDATE_DISABLED
 shot.own_world_3d=true
 shot.use_occlusion_culling=false
 RenderingServer.directional_shadow_atlas_set_size(1024,true)
 root.add_child(shot)
 stage=Node3D.new()
 shot.add_child(stage)
 world_env=WorldEnvironment.new()
 world_env.environment=Day.make_environment()
 stage.add_child(world_env)
 sun=DirectionalLight3D.new()
 sun.rotation_degrees=Day.SUN_ROTATION
 sun.light_energy=Day.SUN_ENERGY
 sun.shadow_enabled=OS.get_environment("SHADOWS")=="1"
 sun.directional_shadow_max_distance=110.0
 stage.add_child(sun)
 wm=WorldManager.new()
 stage.add_child(wm)
 wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"), int(OS.get_environment("TEX")))
 wm._occlusion_enabled=false
 wm._layer_flags["pois"]=false
 camera=Camera3D.new()
 camera.physics_interpolation_mode=Node.PHYSICS_INTERPOLATION_MODE_OFF
 camera.near=0.12
 camera.far=450
 stage.add_child(camera)
 camera.make_current()
 camera.keep_aspect=Camera3D.KEEP_HEIGHT
 decor=Decor.new()
 stage.add_child(decor)
 var aerial:=mode=="high"
 var coastal_overview:=mode=="sky"
 var focus:=FIRE if mode in ["lift_near","rise"] else (Vector3(327.,5.,144.) if coastal_overview else Vector3(987,5,20))
 wm._near_radius=(770.0 if coastal_overview else 310.0) if not aerial else 8.0
 wm._mid_radius=(840.0 if coastal_overview else 480.0) if not aerial else 12.0
 wm._unload_radius=(960.0 if coastal_overview else 610.0) if not aerial else 18.0
 wm._auto_facade_radius=365.0 if not aerial and not coastal_overview else 10.0
 wm._auto_facade_unload_radius=510.0
 wm._max_auto_facades_per_frame=3
 if not aerial:
  aim(Vector3(1045,25,37),Vector3(965,2,24),43.0,400)
  wm.update_streaming(focus,true)
  var settled:=0
  for j in range(340):
   await create_timer(.006).timeout
   wm.update_streaming(focus,false)
   var info:=wm.get_stream_debug()
   if int(info["candidates"])==0 and int(info["io_running"])==0 and int(info["deco_running"])==0 and int(info["io_ready"])==0 and wm._auto_facade_queue.is_empty():
    settled+=1
   else:
    settled=0
   if settled>=12:
    break
  if not coastal_overview:lock_facades(focus)
  print("GAMAZO_STREAM ",wm.get_stream_debug()," zone ",wm.zone_interpreter.active_zones.has("centro/caseta_bombas"))
 if not aerial and mode not in ["lift_near","rise","sky"]:
  shore=Shore.new(); decor.add_child(shore); shore.setup(decor)
  if OS.get_environment("LEVELS")=="1": ground_probe(shore.shore,shore.inner)
  cuts=Cuts.new(); cuts.init(wm,decor,shore.common_masks(),shore.period_masks())
 mount_native_skyline()
 if mode not in ["high","pump","keel","end","sky"]:
  lock_shot_facades(mode,focus,a)
 var native_material: ShaderMaterial=wm._overview._sea_mi.material_override
 configure_sea(native_material)
 print("GAMAZO_NATIVE ",{"rendering":RenderingServer.get_current_rendering_method(),"grass":wm._terrain_mat.get_shader_parameter("pereda_grass_enabled"),"cliffs":wm._terrain_mat.get_shader_parameter("magdalena_cliffs")!=null,"water":native_material.get_shader_parameter("use_water_slopes")})
 if mode=="scout" or mode=="high":
  decor.hide()
  var probes: Array = [["gate",Vector3(1031,12,44),Vector3(1010,0,33),52,320],["dock",Vector3(1033,33,40),Vector3(958,1.8,29),42,380],["bottom",Vector3(1005,8,29),Vector3(940,0,24),50,250],["caseta",Vector3(1023,10,23),Vector3(993,7,6),53,260],["west",Vector3(865,23,5),Vector3(966,0.0,25),47,380],["high",Vector3(530,1120,520),Vector3(545,0,-120),45,5600],["mid",Vector3(1019,154,143),Vector3(969,3,26),45,4200]]
  for p in probes:
   if aerial and p[0] not in ["high","mid"]: continue
   if not aerial and p[0] in ["high","mid"]: continue
   aim(p[1],p[2],p[3],p[4])
   await obtain(str(p[0])+".jpg",1.3)
 elif mode=="facade_probe":
  for e in [["dock_now",10.50],["entry",18.20],["gate_set",25.70],["seat",31.00],["drain",39.80],["ret",56.00],["arrive",9.15]]:
   var g:=str(e[0]);var t:=float(e[1]);pose(g,t)
   await obtain(g+".jpg",t)
 elif mode=="shore_debug":
  pose("dock_now",10.4)
  await process_frame
  await obtain("original.jpg",10.4)
  var b:MeshInstance3D=wm._overview._sea_mi
  var base:=b.material_override
  var flat:=StandardMaterial3D.new();flat.albedo_color=Color("2585a0")
  b.material_override=flat
  await process_frame
  await obtain("flat_sea.jpg",10.4)
  b.material_override=base
  shore.hide()
  await process_frame
  await obtain("native_only.jpg",10.4)
  shore.show()
  var overlays:Array[Node3D]=[]
  for ch:WorldChunk in wm._loaded_chunks.values():
   if ch._zone_overlay!=null:
    overlays.append(ch._zone_overlay); ch._zone_overlay.hide()
  await process_frame
  await obtain("overlays_hidden.jpg",10.4)
  for z:Node3D in overlays:z.show()
  for ch:WorldChunk in wm._loaded_chunks.values():
   for m:MeshInstance3D in [ch._terrain_mi,ch._sidewalks_mi,ch._pedestrian_mi,ch._markings_mi,ch._roads_minor_mi,ch._roads_major_mi]:
    if is_instance_valid(m):m.hide()
  await process_frame
  await obtain("land_hidden.jpg",10.4)
 elif mode=="scout2":
  var sample:Array=[["dock_now",10.4],["dock_now",13.5],["entry",14.65],["entry",16.7],["entry",18.5],["entry",21.2],["gate_set",24.6],["gate_set",26.0],["gate_set",27.3],["seat",28.4],["seat",29.65],["seat",31.0],["drain",37.2],["drain",43.5],["ret",56.0],["end",69.1]]
  for e in sample:
   var g:=str(e[0]); var t:=float(e[1]); pose(g,t)
   await process_frame
   await process_frame
   await obtain(g+str(t)+".jpg",t)
 else:
  var start:=int(a[1]); var count:=int(a[2]); var offset:=float(a[3]); var fps:=float(a[4]); var stride:=int(a[5]) if a.size()>=6 else 1
  for i in range(start,start+count,stride):
   var t:=offset+i/fps
   pose(mode,t)
   if i==start:
    await process_frame
    await process_frame
   await obtain("%06d.jpg"%i,t)
  print("SHOT ",mode," ",start," ",count)
 quit()
func aim(p: Vector3,q:Vector3,f:float,v:float) -> void:
 camera.position=p
 camera.set_perspective(f,0.12,v)
 camera.look_at(q,Vector3.UP)
 camera.reset_physics_interpolation()
 camera.force_update_transform()
func obtain(name:String, phase:float) -> void:
 var m:=wm._overview._sea_mi.material_override as ShaderMaterial
 if m!=null:m.set_shader_parameter("frozen_phase",phase)
 if sea_historic!=null:
  sea_historic.set_shader_parameter("frozen_phase",phase)
  decor.inside.material_override.set_shader_parameter("frozen_phase",phase)
 shot.render_target_update_mode=SubViewport.UPDATE_ONCE
 await process_frame
 await RenderingServer.frame_post_draw
 var im:=shot.get_texture().get_image()
 im.save_jpg(output_dir.path_join(name),.92)
func pose(g:String,t:float) -> void:
 var era:=g in ["entry","gate_set","seat","pump","drain","keel"]
 if is_instance_valid(cuts):cuts.use_period(era)
 if is_instance_valid(shore):shore.era(era)
 wm._overview._sea_mi.position.y=.28
 decor.animate(t,g,era)
 wm.visible=g!="pump"
 skyline.visible=g!="pump"
 if is_instance_valid(facades):facades.visible=g!="pump"
 var p:=Vector3.ZERO
 var q:=Vector3.ZERO
 var f:=47.0
 var far_dist:=435.0
 var ortho:=0.0
 match g:
  "lift_near":
   var u:=smoothstep(.28,1.09,t)
   p=Vector3(-360.4,8.25,199.70).lerp(FIRE+Vector3(0.6,29.0,2.6),u)
   q=Vector3(-369.0,6.85,198.5).lerp(FIRE+Vector3(0.,-.95,0.),u)
   f=lerpf(60.,52.,u)
  "rise":
   var times:Array[float]=[1.10,1.57,2.13,2.75,3.27]
   var heights:Array[float]=[31.,73.,166.,362.,686.]
   var j:=step_index(t,times)
   var u:=smoothstep(times[j],times[j]+.24,t)
   var h:=heights[j]*(1.+u*.12)
   q=FIRE+Vector3(0.,-1.0,0.)
   p=q+Vector3(0.,h,h*.092)
   f=53.
   far_dist=3700.
  "sky":
   var u:=smoothstep(3.82,6.81,t)
   q=Vector3(-369.35,2.4,198.45).lerp(Vector3(991.5,3.55,16.7),u)
   p=q+Vector3(0.,820.0,75.44)
   f=53.
   far_dist=6150.
  "arrive":
   var times:Array[float]=[6.85,7.31,7.80,8.31,8.87]
   var heights:Array[float]=[478.,279.,166.,110.,75.]
   var lean:Array[float]=[.095,.18,.43,.91,1.56]
   var j:=step_index(t,times)
   var u:=smoothstep(times[j],times[j]+.33,t)
   var h:=heights[j]*(1-u*.10)
   q=Vector3(991.5,3.55,16.7).lerp(decor.to_global(Vector3(84.,3.,4.2)),float(j)/4.)
   var cp:Vector3=decor.to_global(Vector3(195.5,77.,25.0))
   var dxz:=Vector3(cp.x-q.x,0.,cp.z-q.z).normalized()
   p=q+dxz*h*lean[j]+Vector3.UP*h;f=lerpf(53.,64.,float(j)/4.)
   far_dist=3700.
  "dock_now":
   var u:=smoothstep(9.42,14.36,t)
   p=decor.to_global(Vector3(190.,75.2,23.9).lerp(Vector3(160.5,49.4,24.2),u))
   q=decor.to_global(Vector3(84.,3.,4.2).lerp(Vector3(108.,3.1,-1.5),u))
   f=lerpf(66.,65.,u)
  "entry":
   var u:=smoothstep(14.36,24.2,t)
   p=decor.to_global(Vector3(173.0,19.8,27.5).lerp(Vector3(141.9,15.2,31.7),u))
   q=decor.to_global(Vector3(128.0,3.8,0.7).lerp(Vector3(86.0,3.6,.35),u))
   f=54.
  "gate_set":
   var u:=smoothstep(24.2,31.00,t)
   var pg:Vector3=decor.historic_gate.position
   p=decor.to_global(Vector3(184.5,23.4,49.0).lerp(Vector3(155.7,14.9,36.4),u))
   q=decor.to_global(Vector3(pg.x-lerpf(5.7,2.1,u),3.45,pg.z-lerpf(3.8,1.1,u)))
   f=53.
  "seat":
   var u:=smoothstep(27.8,31.45,t)
   var pg:Vector3=decor.historic_gate.position
   p=decor.to_global(Vector3(147.8,11.0,19.9).lerp(Vector3(144.8,10.0,18.5),u))
   q=decor.to_global(Vector3(pg.x-.65,3.3,1.3))
   f=52.
  "pump":
   var u:=smoothstep(31.45,34.8,t)
   p=decor.to_global(Vector3(197.8,-41.40,154.2).lerp(Vector3(197.95,-41.20,153.45),u))
   q=decor.to_global(Vector3(201.32,-41.69,150.20))
   f=43.0
  "drain":
   var u:=smoothstep(34.8,46.4,t)
   p=Vector3(1036,20.0,47.1).lerp(Vector3(1028,17.6,43.8),u)
   q=Vector3(960.5,2.37,25.0)
   f=47.0
  "keel":
   var u:=smoothstep(44.45,50.2,t)
   p=decor.to_global(Vector3(104,2.32,4.3).lerp(Vector3(100.9,2.49,4.1),u))
   q=decor.to_global(Vector3(74,1.69,-.09))
   f=46.0
  "ret":
   var u:=smoothstep(50.2,60.95,t)
   p=decor.to_global(Vector3(160,16.4,25.3).lerp(Vector3(167.5,29.6,26.8),u))
   q=decor.to_global(Vector3(119.0,3.75,-2.2).lerp(Vector3(98.0,3.6,11.8),u))
   f=lerpf(51.,62.,u)
  "end":
   var u:=smoothstep(60.95,71.0,t)
   p=decor.to_global(Vector3(79.0,15.3,-11.5).lerp(Vector3(74.3,16.5,-11.0),u))
   q=decor.to_global(Vector3(131.5,3.65,6.0).lerp(Vector3(132.5,3.25,10.2),u))
   f=52.0
 aim(p,q,f,far_dist)
 if ortho>0: camera.set_orthogonal(ortho,.30,far_dist)
 if g=="pump":
  world_env.environment.ambient_light_energy=.23
  sun.light_energy=.43
 else:
  world_env.environment.ambient_light_energy=.56
  sun.light_energy=Day.SUN_ENERGY
func ground_probe(a:Array,b:Array)->void:
 for p:Vector2 in a+b+[Vector2(29,24),Vector2(58,24),Vector2(88,24),Vector2(116,24),Vector2(142,22)]:
  var v:Vector3=decor.to_global(Vector3(p.x,0.,p.y))
  var sp:=get_world().intersect_ray(PhysicsRayQueryParameters3D.create(v+Vector3.UP*15.,v-Vector3.UP*3.))
  print("GAMAZO_LEVEL ",p, " ",sp.get("position","-") ," mesh ", wm._sample_world_y(v.x,v.z,wm._get_space_state()))
func get_world()->PhysicsDirectSpaceState3D:return shot.find_world_3d().direct_space_state
func configure_sea(src:ShaderMaterial)->void:
 sea_historic=src.duplicate() as ShaderMaterial
 var shader:=Shader.new()
 var code:=src.shader.code
 code=code.replace("varying vec2 world_xz;", "varying vec2 world_xz; varying vec2 mouth;")
 code=code.replace("world_xz = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;", "mouth=VERTEX.xz; world_xz=(MODEL_MATRIX*vec4(VERTEX,1.)).xz;")
 code=code.replace("void fragment() {", "void fragment() { if (mouth.x<133.5 && abs(mouth.y)>7.75) discard; float delt=mouth.x-133.5; if(mouth.y<(-16.50+0.015*delt)) discard;")
 shader.code=code;sea_historic.shader=shader
 for uniform in src.shader.get_shader_uniform_list():
  var prop:String=uniform["name"]
  if prop not in ["shore_height"]:
   var val:Variant=src.get_shader_parameter(prop)
   if val!=null:sea_historic.set_shader_parameter(prop,val)
 decor.outside.material_override=sea_historic
 var inside:=src.duplicate() as ShaderMaterial
 decor.inside.material_override=inside
 # Extend the approach out of the toe shot with a slope settling onto the original bay plane.
 var xs:Array[float]=[130.89,131.59,134.0,140.,151.,162.,173.,185.,198.,212.,227.,244.,265.,292.,324.,367.]
 var st:=SurfaceTool.new();st.begin(Mesh.PRIMITIVE_TRIANGLES)
 for i in range(xs.size()-1):
  var a:=xs[i];var b:=xs[i+1]
  var y1:=-2.99*smoothstep(187.,363.,a);var y2:=-2.99*smoothstep(187.,363.,b)
  var w1:=lerpf(35.1,107.,smoothstep(134.,246.,a)); var w2:=lerpf(35.1,107.,smoothstep(134.,246.,b))
  for v:Vector3 in [Vector3(a,y1,-w1),Vector3(b,y2,-w2),Vector3(a,y1,w1),Vector3(b,y2,-w2),Vector3(b,y2,w2),Vector3(a,y1,w1)]:st.add_vertex(v)
 st.generate_normals();decor.outside.mesh=st.commit()
func step_index(t:float,edges:Array[float])->int:
 var i:=0
 for j in range(1,edges.size()):
  if t>=edges[j]-.0001:i=j
 return i
func lock_facades(focus:Vector3)->void:
 var frustum:Array[Plane]=[]
 for ch:WorldChunk in wm._loaded_chunks.values():
  if ch._zone_overlay == null:continue
  ch._zone_overlay.set_detail_scale(2.05)
  var populate:=focus+Vector3(0.,0.,-67.)
  ch._zone_overlay.update_facade_cells(populate,frustum,10000)
  ch._zone_overlay.set_process(false)
 print("GAMAZO_FACADES_PINNED ",wm._loaded_chunks.size())
func mount_native_skyline() -> void:
 skyline=Node3D.new(); skyline.name="Geometria_nativa_de_fondo"; stage.add_child(skyline)
 var n:=0
 for v:Variant in wm.world_index["chunks"]:
  var d:=v as Dictionary
  var x:=int(d["cx"]); var y:=int(d["cy"])
  if x<26 or x>35 or y<10 or y>15 or not d.get("has_buildings_mesh",false): continue
  if wm._loaded_chunks.has(Vector2i(x,y)): continue
  var path:=wm._world_dir.path_join(str(d["dir"])).path_join("buildings_mesh.bin")
  if not FileAccess.file_exists(path): continue
  var b:=WorldDataLoader.load_buildings_mesh(path,wm._bldg_mats)
  if b==null: continue
  var p:=MeshInstance3D.new(); p.mesh=b; p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
  p.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
  var ctr:Array=d["center_world_xz"]; p.position=Vector3(float(ctr[0]),0,float(ctr[1]))
  skyline.add_child(p); n+=1
 print("GAMAZO_NATIVE_SKYLINE ", n)

# Native facade generator, with a fixed stream set for repeatable movie captures.
# Separate subtree leaves roads, coastline, roofs, building volumes and manual landmarks intact.
func lock_shot_facades(mode:String, focus:Vector3, args:PackedStringArray) -> void:
 facades=Node3D.new();facades.name="Fachadas_nativas_fijas";stage.add_child(facades)
 var west:=mode in ["lift_near","rise"]
 var views:Array=[]
 var span:=Vector2.ZERO
 match mode:
  "lift_near":span=Vector2(.3,1.1)
  "rise":span=Vector2(1.1,3.85)
  "arrive":span=Vector2(6.85,9.4)
  "dock_now":span=Vector2(9.4,14.36)
  "entry":span=Vector2(14.36,24.2)
  "gate_set":span=Vector2(24.2,27.8)
  "seat":span=Vector2(27.8,31.45)
  "drain":span=Vector2(34.8,44.45)
  "ret":span=Vector2(50.2,60.95)
 if args.size()>=5 and span.y>span.x:
  # Sample the whole shot, not the chunk of frames in this render process.
  for jf in range(21):
   pose(mode,lerpf(span.x,span.y,float(jf)/20.0))
   views.append(camera.get_frustum())
 var eligible:=[]
 for v:Variant in wm.world_index["chunks"]:
  var d:=v as Dictionary
  var x:=int(d["cx"]);var y:=int(d["cy"])
  if not d.get("has_buildings_mesh",false):continue
  if west:
   if y<10 or y>12 or x<27 or x>29:continue
  elif not Vector2i(x,y) in [Vector2i(31,11),Vector2i(30,12),Vector2i(31,12),Vector2i(32,12),Vector2i(30,13),Vector2i(31,13),Vector2i(32,13)]:continue
  eligible.append(d)
 for d:Dictionary in eligible:
  var xy:=Vector2i(int(d["cx"]),int(d["cy"]))
  var ctr:Array=d["center_world_xz"];var ctr2:=Vector2(float(ctr[0]),float(ctr[1]))
  var origin:=Vector3(ctr2.x,0.,ctr2.y)
  var dir:=wm._world_dir.path_join(str(d["dir"]))
  var b:=WorldDataLoader.load_json(dir.path_join("buildings_and_pois.json")) as Dictionary
  if b.is_empty():continue
  var ht:=WorldDataLoader.load_terrain_heights(dir.path_join("terrain_mesh.bin"))
  var data:=wm.auto_facade_system.compute_chunk_auto_facade_data(b,ctr2,ht,wm.asset_catalog,wm._manual_ids_snapshot)
  if int(data.get("face_count",0))<1:continue
  var tile:=ZoneOverlayRenderer.new();tile.name="Toma_%d_%d"%[xy.x,xy.y];tile.position=origin;facades.add_child(tile)
  tile.configure_tiers({},1.0)
  # Keep building walls and window models only. Retain the existing locations and colors
  # of paving, water, lights, cameras and native handcrafted buildings.
  var walls:Array=data.get("overlay_meshes",[])
  for ar:Mesh in walls:
   if ar==null or ar.get_surface_count()==0:continue
   var m:=MeshInstance3D.new();m.mesh=ar;m.position=-origin
   m.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF;m.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
   tile._auto_surf_root.add_child(m)
  var count:=0
  for key:String in data.get("instances",{}):
   var tier:=tile._facade_model_tier(key)
   var reach:=280.0 if tier==0 else (560.0 if tier==1 else 980.0)
   var mesh:=wm.asset_catalog.get_facade_model_mesh(key)
   if mesh==null:continue
   var selected:Array=[]
   for xf:Transform3D in data["instances"][key]:
    if Vector2(xf.origin.x-focus.x,xf.origin.z-focus.z).length_squared()<reach*reach:
     if not in_shot(xf.origin,views):continue
     # A small render bias keeps panes distinct from the GTAB backing face.
     selected.append(Transform3D(xf.basis,xf.origin+xf.basis.z.normalized()*.035))
   if selected.is_empty():continue
   tile._spawn_partitioned_multimeshes(selected,origin,mesh,key,"Fija_",125.,0.,false,false,tile._auto_mm_root)
   count+=selected.size()
  for gi:GeometryInstance3D in tile._auto_mm_root.get_children():gi.visibility_range_end=0.0
  var existing:=wm._loaded_chunks.get(xy) as WorldChunk
  if existing!=null and existing._zone_overlay!=null:
   existing._zone_overlay.set_auto_facades_visible(false)
  print("GAMAZO_V3_FACHADAS ",xy," caras=",data["face_count"]," muros=",tile._auto_surf_root.get_child_count()," vanos_y_detalles=",count," nodos=",tile._auto_mm_root.get_child_count())

func in_shot(point:Vector3, views:Array) -> bool:
 if views.is_empty():return true
 for frustum:Array in views:
  var visible_here:=true
  for pl:Plane in frustum:
   if pl.distance_to(point)>16.0:
    visible_here=false;break
  if visible_here:return true
 return false
