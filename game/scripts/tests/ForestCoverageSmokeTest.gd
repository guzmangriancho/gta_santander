extends SceneTree
var errors := 0
func _initialize() -> void: call_deferred("_run")
func check(pass_ok: bool, label: String) -> void:
	print("PASS " if pass_ok else "FAIL ",label)
	if not pass_ok: errors += 1
func _run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=385.
	w._mid_radius=500.
	w._unload_radius=850.
	w._occlusion_enabled=false
	w._auto_facade_radius=0.
	var target:=Vector3(-12500,24.,1185.)
	w.update_streaming(target,true)
	var tile: WorldChunk = w._loaded_chunks.get(Vector2i(4,9))
	check(tile != null and tile._terrain_canopy != null,"Liencres canopy loads")
	if errors: quit(1);return
	var group:=tile._terrain_canopy
	var estimated:=0
	var all:=0
	var foliage: MultiMeshInstance3D
	for node: MultiMeshInstance3D in group.get_children():
		all+=node.multimesh.instance_count
		if node.get_meta("forest_proxy",false):
			estimated+=node.multimesh.instance_count
			foliage=node
	check(estimated>150 and all<=1100 and group.get_child_count()<=8,"visible forest proxy and bounded instance batches")
	check(foliage != null and foliage.multimesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX].size()==147,"49 triangles per forest proxy")
	check(foliage != null and foliage.cast_shadow==GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,"inferred foliage avoids large shadow cost")
	if foliage != null:
		var n: Array=foliage.get_meta("near_transforms")
		var m: PackedFloat32Array=foliage.get_meta("mid_heights")
		check(n.size()==m.size() and absf(n[0].origin.y-m[0])<=.67,"near / mid data aligned")
	tile.set_hardscape_detail(false)
	tile.apply_lod(1,w._layer_flags)
	check(foliage != null and int(foliage.get_meta("lod",-1))==1,"same batches switch to sampled mid ground without remount")
	w.update_streaming(Vector3(5300,50.,260.),true)
	check(not w._loaded_chunks.has(Vector2i(4,9)),"western tile unloads")
	w.update_streaming(target,true)
	var reload: WorldChunk = w._loaded_chunks.get(Vector2i(4,9))
	var roundtrip:=0
	if reload != null and reload._terrain_canopy != null:
		for node:MultiMeshInstance3D in reload._terrain_canopy.get_children(): roundtrip+=node.multimesh.instance_count
	check(all==roundtrip,"western tile returns with identical instance count")
	print("FOREST COVERAGE failures=",errors)
	quit(0 if errors==0 else 1)
