extends SceneTree
var failures := 0
func _initialize() -> void: call_deferred("_run")
func check(ok: bool,name: String) -> void:
	print("PASS " if ok else "FAIL ", name)
	if not ok: failures+=1
func _run() -> void:
	var w:=WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=420.
	w._mid_radius=800.
	w._unload_radius=1050.
	w._occlusion_enabled=false
	w._auto_facade_radius=0.0
	var racing:=Vector3(800,20,-1610)
	w.update_streaming(racing,true)
	var samples := [
		[Vector2i(30,15),Vector2(792.62,-1746.12),"ColRoadsMinor"],
		[Vector2i(31,15),Vector2(874.32,-1564.56),"ColSidewalks"],
		[Vector2i(31,14),Vector2(854.55,-1552.96),"ColRoadsMajor"],
		# Ordinary GTAP paving migrated to sidewalk ownership at the old probe.
		[Vector2i(30,15),Vector2(643.56,-1664.87),"ColSidewalks"],
		# Keep an independent point on a retained native GTAP walking face.
		[Vector2i(30,15),Vector2(787.2022,-1717.712),"ColPedestrian"]]
	await physics_frame
	await physics_frame
	var space:=w.get_world_3d().direct_space_state
	var bodies := {}
	for sample: Array in samples:
		var tile: WorldChunk = w._loaded_chunks.get(sample[0])
		check(tile!=null,"chunk exists")
		if tile==null: continue
		tile.set_hardscape_detail(true)
		tile.apply_lod(1,w._layer_flags)
		check(tile._terrain_mi.mesh==tile._terrain_mesh_near,"street grade preserved in transition tier")
		check(tile._roads_minor_mi.visible and tile._sidewalks_mi.visible and tile._pedestrian_mi.visible,"native urban layers remain during transition")
		var p: Vector2 = sample[1]
		var hit:=space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p.x,100.,p.y),Vector3(p.x,-5.,p.y),3))
		check(not hit.is_empty() and str(hit.collider.name).begins_with(sample[2]),"physical surface: "+str(sample[2]))
		bodies[sample[0]]=tile._collider_bodies.size()
		tile.set_hardscape_detail(false)
		tile.apply_lod(1,w._layer_flags)
		check(tile._terrain_mi.mesh==tile._terrain_mesh_mid and not tile._roads_minor_mi.visible,"far tier keeps lightweight fallback")
		check(tile._collider_bodies.size()==bodies[sample[0]],"LOD never rebuilds or duplicates collision")
		tile.apply_lod(0,w._layer_flags)
		check(tile._terrain_mi.mesh==tile._terrain_mesh_near,"return to near grade")
	var target: WorldChunk=w._loaded_chunks[Vector2i(30,15)]
	var center:=target.center_xz
	w.update_streaming(Vector3(center.x-545.,racing.y,center.y),true)
	check(target.lod_tier==1 and target._roads_minor_mi.visible and target._terrain_mi.mesh==target._terrain_mesh_near,"camera movement uses transition band")
	w.update_streaming(Vector3(center.x-755.,racing.y,center.y),true)
	check(target.lod_tier==1 and not target._roads_minor_mi.visible and target._terrain_mi.mesh==target._terrain_mesh_mid,"camera motion beyond band uses distant fallback")
	w.update_streaming(racing,true)
	check(target.lod_tier==0 and target._roads_minor_mi.visible and target._terrain_mi.mesh==target._terrain_mesh_near,"return keeps asphalt and collision grade")
	for sample: Array in [[Vector2i(8,8),Vector2(-10566.77,1765.07),"Mortera"],[Vector2i(28,12),Vector2(-265.58,-133.42),"Centro"]]:
		var point: Vector2=sample[1]
		w.update_streaming(Vector3(point.x,60.,point.y),true)
		var other: WorldChunk=w._loaded_chunks.get(sample[0])
		check(other!=null,"load "+str(sample[2]))
		if other==null:continue
		await physics_frame
		await physics_frame
		other.set_hardscape_detail(true)
		other.apply_lod(1,w._layer_flags)
		check(other._terrain_mi.mesh==other._terrain_mesh_near and other._sidewalks_mi.visible,"retains sidewalk and exact ground in "+str(sample[2]))
		var q:=space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(point.x,100.,point.y),Vector3(point.x,-5.,point.y),3))
		check(not q.is_empty() and str(q.collider.name).begins_with("ColSidewalks"),"native sidewalk collision in "+str(sample[2]))
	print("HARDSCAPE LOD failures=",failures)
	quit(0 if failures==0 else 1)
