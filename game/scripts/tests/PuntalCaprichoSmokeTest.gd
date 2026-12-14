extends SceneTree
const SITE := Vector3(2941.,0.,666.)
const ANGLE := deg_to_rad(27.6)
var failures := 0
func _initialize() -> void:
	call_deferred("_run")
func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)
func here(x: float,y: float,z: float) -> Vector3:
	return SITE+Vector3(x*cos(ANGLE)-z*sin(ANGLE),y,x*sin(ANGLE)+z*cos(ANGLE))
func hit(st: PhysicsDirectSpaceState3D,a: Vector3,b: Vector3,mask: int) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(a,b,mask)
	q.hit_back_faces = true
	return st.intersect_ray(q)
func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 270.
	wm._mid_radius = 280.
	wm._unload_radius = 490.
	wm.update_streaming(SITE,true)
	for i in range(5): await physics_frame
	var chunk := wm._loaded_chunks.get(Vector2i(35,10)) as WorldChunk
	check(chunk != null,"El Capricho chunk streams")
	if chunk == null:
		quit(1)
		return
	var found := 0
	for item: Dictionary in chunk.get_placed_zone_items():
		if item.get("id")=="puntal_capricho" and item.get("collision_asset_id")=="puntal_capricho_colision": found+=1
	check(found==1 and chunk.building_count==0,"one kiosk on chunk with no native building")
	var st := root.world_3d.direct_space_state
	var roof := hit(st,here(-2,12,1),here(-2,4,1),4)
	check(not roof.is_empty() and absf(roof.position.y-7.1)<.1,"gable collision")
	var wing := hit(st,here(4,12,2),here(4,4,2),4)
	check(not wing.is_empty() and wing.position.y>5.7 and wing.position.y<6.3,"side canopy collision")
	var floor_hit := hit(st,here(3.4,5,3.1),here(3.4,3,3.1),4)
	check(not floor_hit.is_empty() and absf(floor_hit.position.y-3.97)<.02,"walkable side bay")
	var step := hit(st,here(.3,4,6.05),here(.3,2.6,6.05),4)
	var terrain := hit(st,here(.3,4,6.45),here(.3,2.8,6.45),1)
	check(not step.is_empty() and not terrain.is_empty() and absf(step.position.y-terrain.position.y)<.28,"lowest step meets native sand")
	check(hit(st,here(2.2,4.85,5.64),here(2.2,4.85,2.23),4).is_empty(),"entrance between the service counter and terrace is open")
	check(not hit(st,here(-1,4.6,4.2),here(-1,4.6,1.2),4).is_empty(),"opaque bar counter stops player")
	wm.update_streaming(Vector3(-200.,8.,80.),true)
	for i in range(5): await physics_frame
	check(hit(st,here(-2,12,1),here(-2,3,1),4).is_empty(),"kiosk collision streams out")
	quit(0 if failures==0 else 1)
