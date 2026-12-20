extends SceneTree
## Validate the common GTAP material on real baked chunks, plus special
## pavement and the unchanged native island. No geometry is reconstructed.
var errors := 0
var wm: WorldManager
const MAG := Vector2i(34,13)
const PARK := Vector2i(33,13)
const GRASS := Color(.35,.65,.37)
const EDGE := Color(.25,.47,.27)

func _initialize() -> void: call_deferred("run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	if not ok: errors += 1

func count_class(m: Mesh, tag: Color) -> int:
	var count := 0
	for i: int in m.get_surface_count():
		var arr := m.surface_get_arrays(i)
		var cols: PackedColorArray = arr[Mesh.ARRAY_COLOR]
		if cols.is_empty(): continue
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		if idx.is_empty(): continue
		for k: int in range(0,idx.size(),3):
			if WorldDataLoader._same_bake_color(cols[idx[k]],tag) and WorldDataLoader._same_bake_color(cols[idx[k+1]],tag) and WorldDataLoader._same_bake_color(cols[idx[k+2]],tag): count += 1
	return count

# The promenade override groups faces by material, changing their order.
# Compare a multiset of oriented triangles instead of the packed sequence.
func face_multiset(mesh: Mesh) -> Dictionary:
	var result := {}
	var faces := mesh.get_faces()
	for i in range(0, faces.size(), 3):
		var triple := [faces[i], faces[i+1], faces[i+2]]
		result[triple] = int(result.get(triple, 0)) + 1
	return result

func load_area(at: Vector3) -> void:
	wm.update_streaming(at,true)
	for i in 6: await physics_frame

func check_chunk(key: Vector2i, at: Vector3, label: String) -> void:
	await load_area(at)
	var ch: WorldChunk = wm._loaded_chunks.get(key)
	check(ch!=null and ch._pedestrian_mi!=null,label+" chunk loads")
	if ch==null or ch._pedestrian_mi==null:return
	var mesh := ch._pedestrian_mi.mesh
	check(mesh.surface_get_material(0)==wm._ped_mat,label+" native GTAP shader installed")
	check(count_class(mesh,GRASS)>0 and count_class(mesh,EDGE)>0,label+" baked park deck and edge are present")
	check(face_multiset(mesh)==face_multiset(ch._pedestrian_base_mesh),label+" no replacement/duplicate geometry")

func run() -> void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=240.;wm._mid_radius=405.;wm._unload_radius=460.;wm._auto_facade_radius=0.;wm._occlusion_enabled=false
	var tex := wm._terrain_mat.get_shader_parameter("pereda_grass") as Texture2D
	check(tex!=null and wm._terrain_mat.get_shader_parameter("pereda_grass_enabled") and wm._ped_mat.get_shader_parameter("turf")==tex and wm._ped_mat.get_shader_parameter("turf_enabled"),"GTAP and near terrain share one grass texture instance")
	check(wm._overview._overview_mi.mesh.surface_get_material(0).get_shader_parameter("pereda_grass")==tex,"coarse terrain uses the same native texture")
	check(wm._ped_mat.get_shader_parameter("stone_enabled") and wm._ped_mat.get_shader_parameter("stone")==wm._sidewalk_mat.albedo_texture,"old stone class unaffected")
	var m := Vector3(2520,10,-715)
	await check_chunk(MAG,m,"La Magdalena")
	await check_chunk(PARK,Vector3(1920,30,-759),"Camello / Alto de Miranda")
	wm.reload_asset_zones()
	await check_chunk(MAG,m,"La Magdalena after F5 zone reload")
	await load_area(Vector3(-1100,22,450))
	check(not wm._loaded_chunks.has(MAG),"far chunk unloads")
	await check_chunk(MAG,m,"La Magdalena after streaming re-entry")
	print("NATIVE_PARK_TURF failures=",errors);quit(1 if errors else 0)
