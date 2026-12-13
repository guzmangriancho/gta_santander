extends SceneTree
var failures:=0

func _initialize() -> void: call_deferred("_run")

func require(ok: bool,label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	if not ok: failures+=1

func _run() -> void:
	var world:=WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius=310.
	world._mid_radius=435.
	world._unload_radius=615.
	world._auto_facade_radius=0.
	world._occlusion_enabled=false
	var focus:=Vector3(5558.,50.,1440.)
	var key:=Vector2i(40,9)
	world.update_streaming(focus,true)
	var tile: WorldChunk=world._loaded_chunks.get(key)
	require(tile!=null and tile._terrain_canopy!=null,"eastern tile loads native canopy")
	if failures: quit(1); return
	var batch: MultiMeshInstance3D=tile._terrain_canopy.get_child(0)
	var m:=batch.multimesh
	var count:=0
	for item: MultiMeshInstance3D in tile._terrain_canopy.get_children(): count+=item.multimesh.instance_count
	require(tile._terrain_canopy.get_child_count()<=4 and count>200,"hundreds of placements use at most four foliage batches")
	var transform_near:=m.get_instance_transform(0)
	var mid_heights: PackedFloat32Array=batch.get_meta("mid_heights")
	tile.apply_lod(1,world._layer_flags)
	await process_frame
	RenderingServer.force_sync()
	var transform_mid:=m.get_instance_transform(0)
	require(transform_mid.origin.is_equal_approx(Vector3(transform_near.origin.x,mid_heights[0],transform_near.origin.z)),"LOD snaps to own triangle without horizontal shift")
	require(absf(transform_mid.origin.y-transform_near.origin.y)<=.67 and transform_mid.basis.is_equal_approx(transform_near.basis),"same tree and scale, under 67 cm step bound")
	tile.apply_lod(0,world._layer_flags)
	await process_frame
	RenderingServer.force_sync()
	require(m.get_instance_transform(0).is_equal_approx(transform_near),"return to original exact ground")
	world.reload_asset_zones()
	require(tile._terrain_canopy.get_child_count()<=4 and tile._terrain_canopy.get_child(0)==batch,"zone reload does not duplicate canopy")
	world.update_streaming(Vector3(-10470,72.,1760),true)
	require(not world._loaded_chunks.has(key),"tile unloads across map")
	world.update_streaming(focus,true)
	var remote: WorldChunk=world._loaded_chunks.get(key)
	var count2:=0
	for item: MultiMeshInstance3D in remote._terrain_canopy.get_children(): count2+=item.multimesh.instance_count
	require(remote!=tile and count2==count,"return streams same canopy from disk")
	require(not FileAccess.file_exists(world._world_dir.path_join("chunks/c_30_11/terrain_canopy.bin")),"bay holdout has no generated data")
	print("VEGETACION_MAPA failures=",failures)
	quit(0 if failures==0 else 1)
