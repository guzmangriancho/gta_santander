extends SceneTree
## Headless focused placement and traversal checks for Plaza de los Condes.
const WEST := Vector3(-10519.9653, 0, 1822.68212)
const AXIS := Vector3(0.9399967, 0, -0.3411835)
const SOUTH := Vector3(0.3411835, 0, 0.9399967)
const CROSS := 28.9342
var failed := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok: failed += 1

func pos(s: float, t: float, y: float) -> Vector3:
	return WEST + s*AXIS + t*SOUTH + y*Vector3.UP

func down(state: PhysicsDirectSpaceState3D, s: float, t: float) -> float:
	var ray := PhysicsRayQueryParameters3D.create(pos(s,t,80),pos(s,t,60),1|2|4)
	ray.hit_back_faces = true
	var hit := state.intersect_ray(ray)
	return -1.0 if hit.is_empty() else hit.position.y

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 225.0
	wm._mid_radius = 225.0
	wm._auto_facade_radius = 0.0
	wm._occlusion_enabled = false
	wm.update_streaming(pos(32,0,70),true)
	await process_frame
	for i in range(5): await physics_frame
	var chunk := wm._loaded_chunks.get(Vector2i(8,8)) as WorldChunk
	if chunk == null:
		check(false,"Mortera chunk streams")
		quit(1)
		return
	var items: Array = chunk.get_placed_zone_items()
	var trees := 0
	var plaza := 0
	var monuments := 0
	var church := 0
	var obsolete := 0
	for item: Dictionary in items:
		var id: String = item.get("id","")
		if id.begins_with("condes_arbol_"): trees += 1
		if id.begins_with("campa_banco_"): obsolete += 1
		if id == "mortera_plaza_condes" and item.get("collision_asset_id") == "mortera_plaza_condes_colision": plaza += 1
		if id == "monolito_condes": monuments += 1
		if id == "mortera_iglesia": church += 1
	check(plaza==1 and monuments==1 and church==1 and trees==8 and obsolete==0,"one island, one moved monolith, eight trees, existing church, no placeholder seats (%d/%d/%d/%d/%d)" % [plaza,monuments,trees,church,obsolete])
	var st := root.world_3d.direct_space_state
	for pair in [[17.5,2.55],[51.1,2.58]]:
		var base := down(st,pair[0],pair[1]+.50)
		var seat := down(st,pair[0],pair[1]+.01)
		check(seat-base > .30 and seat-base < .60,"slatted bench at axis %.1f, seat %.2fm above paving" % [pair[0],seat-base])
	var ped := PedestrianController.new()
	root.add_child(ped)
	ped.set_active(true)
	ped._walk_toggled = true
	for direction: float in [1.0,-1.0]:
		var start := pos(CROSS,-11.7*direction,down(st,CROSS,-11.7*direction))
		ped.teleport_to(start, atan2(-SOUTH.x*direction,-SOUTH.z*direction))
		for i in range(10): await physics_frame
		var key := InputEventKey.new()
		key.physical_keycode = KEY_W
		key.pressed = true
		Input.parse_input_event(key)
		Input.flush_buffered_events()
		for i in range(2600):
			await physics_frame
			if direction*(ped.position-WEST).dot(SOUTH)>11.2: break
		var reached := (ped.position-WEST).dot(SOUTH)
		check(reached*direction>11.0 and ped.is_on_floor(),"player using automatic curb handling crosses both rows and island (%.2fm)" % reached)
		key = InputEventKey.new()
		key.physical_keycode = KEY_W
		key.pressed = false
		Input.parse_input_event(key)
		Input.flush_buffered_events()
	quit(1 if failed else 0)
