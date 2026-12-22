extends RefCounted
## Full native building horizon for the Stories aerial zoom. This is a capture
## layer, not a change to the game's normal walking/driving streaming budget.
static func mount(wm: WorldManager, stage: Node3D, camera: Camera3D, cache_dir: String) -> bool:
 var depot:=cache_dir if not cache_dir.is_empty() else wm._world_dir.path_join("zoom_city_lod")
 var inventory_path:=depot.path_join("manifest.json")
 if not FileAccess.file_exists(inventory_path):
  push_error("Zoom Stories: falta el inventario de edificios. Ejecuta preparar-ciudad-zoom.py.");return false
 var inv=JSON.parse_string(FileAccess.get_file_as_string(inventory_path))
 if not inv is Dictionary or not inv.get("tiles",[]) is Array:
  push_error("Zoom Stories: inventario de edificios no válido");return false
 var wanted_rev:=OS.get_environment("ZOOM_MAP_REVISION")
 if not wanted_rev.is_empty() and str(inv.get("revision", ""))!=wanted_rev:
  push_error("Zoom Stories: el inventario no corresponde a ZOOM_MAP_REVISION");return false
 var include: Dictionary={}
 for rec: Dictionary in inv["tiles"]:include[str(rec["id"])]=rec
 var materials:=flat_materials(wm)
 camera.far=maxf(camera.far,34000.)
 wm._overview.set_bay_silhouettes_enabled(false)
 # Sparse film checkouts can mark a chunk streamed even when its ground file
 # is absent. Do not cut a hole in the native overview under the aerial buildings.
 var ground_restored:=0
 for key: Vector2i in wm._loaded_chunks:
  var ch:=wm._loaded_chunks[key] as WorldChunk
  if not is_instance_valid(ch._terrain_mi) or ch._terrain_mi.mesh==null or not ch._terrain_mi.visible:
   wm._overview.set_chunk_loaded(key.x,key.y,false);ground_restored+=1
 wm._overview.flush_mask_texture()
 var horizon:=Node3D.new();horizon.name="Zoom_Catastro_nativo_mapa_completo";stage.add_child(horizon)
 var roofs:=0;var baked_count:=0;var loaded_count:=0;var expected_count:=0;var fallback_count:=0;var zone_tiles:=0;var missing:Array[String]=[]
 for meta_v: Variant in wm.world_index["chunks"]:
  var meta:=meta_v as Dictionary
  if not meta.get("has_buildings_mesh",false):continue
  expected_count+=1
  var id:=str(meta["id"])
  var key:=Vector2i(int(meta["cx"]),int(meta["cy"]))
  if not include.has(id): missing.append(id);continue
  roofs+=int(include[id].get("roof_triangles",0))
  if include[id].get("empty_source",false):missing.append(id);continue
  # Keep original textured/high-detail geometry where the world already streamed it.
  var chunk:=wm._loaded_chunks.get(key) as WorldChunk
  if is_instance_valid(chunk) and is_instance_valid(chunk._buildings_mi) and chunk._buildings_mi.mesh!=null and chunk._buildings_mi.visible:
   chunk._buildings_mi.visibility_range_end=0.;loaded_count+=1;continue
  if include[id].get("fallback_catastro",false):
   if mount_zone_buildings(horizon,wm,id)>0:
    zone_tiles+=1;continue
   fallback_count+=1
  var mesh:=WorldDataLoader.load_buildings_mesh(depot.path_join(id+".bin"),materials)
  if mesh==null: missing.append(id);continue
  var p:=MeshInstance3D.new();p.name=id;p.mesh=mesh
  p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF;p.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
  p.visibility_range_begin=0.;p.visibility_range_end=0.
  var center:Array=meta["center_world_xz"];p.position=Vector3(float(center[0]),0.,float(center[1]));horizon.add_child(p)
  baked_count+=1
 print("STORIES ZOOM MAP | tiles ",loaded_count+baked_count+zone_tiles,"/",expected_count," | streamed detailed ",loaded_count," | static ",baked_count," | zone replacement ",zone_tiles," | Catastro fallback ",fallback_count," | overview ground recovered ",ground_restored," | roof triangles ",roofs," | camera far ",camera.far," | missing ",missing)
 if not missing.is_empty() or loaded_count+baked_count+zone_tiles!=expected_count or expected_count!=int(inv.get("building_tiles",0)) or include.size()!=expected_count:
  push_error("Zoom Stories: cobertura de edificios incompleta");return false
 return true

static func flat_materials(wm:WorldManager)->Array[Material]:
 var swatches:Array[Color]=[Color("c7bda7"),Color("dfd6c6"),Color("bc9f89"),Color("bdac93"),Color("d5cbb8"),Color("bdb1a1"),Color("af7461"),Color("ac7c6d"),Color("c1c5c6"),Color("999486"),Color("a76d56"),Color("626872")]
 var mats:Array[Material]=[]
 for i in range(maxi(wm._bldg_mats.size(),12)):
  var p:=StandardMaterial3D.new();p.albedo_color=swatches[mini(i,swatches.size()-1)];p.roughness=.94;p.metallic_specular=.15
  mats.append(p)
 return mats

static func mount_zone_buildings(parent:Node3D, world:WorldManager, tile:String)->int:
 var zs:=world.zone_interpreter
 if zs==null:return 0
 var objects:Array=[]
 for raw:Dictionary in zs._objetos_by_chunk.get(tile,[]):
  var id:=str(raw.get("asset_id",""))
  if bool(raw.get("is_building",ZoneMapInterpreter.BUILDING_MODELS.has(id))):objects.append(raw)
 if objects.is_empty():return 0
 var sample:=func(x:float,z:float)->float:return world._sample_world_y(x,z,null)
 var spec:=zs.build_standalone_overlay({"objetos":objects},{},world.asset_catalog,sample)
 var n:=0
 for obj:Dictionary in spec.get("placed_items",[]):
  var mesh:=world.asset_catalog.get_model_mesh(str(obj["asset_id"]),false)
  if mesh==null:continue
  var ins:=MeshInstance3D.new();ins.name="Zoom_"+str(obj["id"]);ins.mesh=mesh
  ins.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF;ins.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
  ins.transform=obj["transform_world"];parent.add_child(ins);n+=1
 return n
