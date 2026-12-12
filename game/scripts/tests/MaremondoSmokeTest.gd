extends SceneTree
## godot --headless --path game --script res://scripts/tests/MaremondoSmokeTest.gd

const ANCHOR := Vector3(1584.0, 0.0, -1112.0)
const ALONG := Vector3(0.7141, 0.0, 0.7001)
const BEACH := Vector3(0.7001, 0.0, -0.7141)
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func mark(result: bool, message: String) -> void:
	print("PASS " if result else "FAIL ", message)
	if not result:
		failures += 1

func p(u: float, v: float, y: float = 0.0) -> Vector3:
	return ANCHOR + u * ALONG + v * BEACH + Vector3.UP * y

func down(s: PhysicsDirectSpaceState3D, u: float, v: float, mask: int) -> float:
	var query := PhysicsRayQueryParameters3D.create(p(u, v, 30), p(u, v, 1), mask)
	var hit := s.intersect_ray(query)
	return -1.0 if hit.is_empty() else (hit["position"] as Vector3).y

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 420.0
	wm._mid_radius = 420.0
	wm._occlusion_enabled = false
	wm.update_streaming(ANCHOR, true)
	for i in range(9):
		await physics_frame
	var ch := wm._loaded_chunks.get(Vector2i(32,14)) as WorldChunk
	if ch == null:
		printerr("Maremondo chunk missing")
		quit(1)
		return
	var state := root.world_3d.direct_space_state
	var listed := 0
	for item in ch.get_placed_zone_items():
		if item.get("asset_id") == "maremondo" and item.get("collision_asset_id") == "maremondo_colision":
			listed += 1
	mark(listed == 1, "exactly one streamed landmark with collision")
	for s: Array in [[-9.0,-7.0,12.75,"flat roof"],[-0.9,-6.7,20.48,"tower"],[-30.0,-7.0,9.12,"west terrace"],[23.0,-5.0,9.12,"east terrace"],[26.0,11.4,6.13,"lower deck"],[37.3,13.5,6.985,"beach stair walk surface"]]:
		var y := down(state,float(s[0]),float(s[1]),4)
		mark(absf(y-float(s[2]))<.10,"%s at %.3f (expect %.3f)" % [s[3],y,s[2]])
	var wall := state.intersect_ray(PhysicsRayQueryParameters3D.create(p(-8,-19,10.0),p(-8,-10,10.0),4))
	mark(not wall.is_empty(),"street wall blocks entry into exterior-only model")
	mark(down(state,13.0,25.0,4)<0.0 and down(state,13.0,25.0,1)>2.0,"beach cosmetic layer adds no collider")
	var upper_y := down(state,37.3,8.0,1|2|4)
	var lower_y := down(state,37.3,19.2,1|2|4)
	mark(absf(upper_y-9.12)<0.08 and lower_y>4.0 and lower_y<4.7,"stairs connect terrace to existing beach grade (%.3f to %.3f)" % [upper_y,lower_y])
	# The player capsule, floor angle and snap are identical to runtime. Drive it
	# directly with move_and_slide, so no injected input or camera state is required.
	var ped := PedestrianController.new()
	root.add_child(ped)
	ped.set_active(true)
	ped.set_physics_process(false)
	ped.position = p(37.35,7.8,9.2)
	for i in range(755):
		await physics_frame
		ped.velocity = 2.35*BEACH + Vector3.DOWN*2.0
		ped.move_and_slide()
	var landing := (ped.position-ANCHOR).dot(BEACH)
	mark(landing > 19.3 and ped.is_on_floor() and ped.position.y < 4.9, "player capsule reaches beach without a snag (v %.2f, y %.2f)" % [landing,ped.position.y])
	for i in range(1330):
		await physics_frame
		ped.velocity = -2.35*BEACH + Vector3.DOWN*2.0
		ped.move_and_slide()
	var top := (ped.position-ANCHOR).dot(BEACH)
	mark(top < 8.5 and ped.is_on_floor() and absf(ped.position.y-9.12)<0.15,"player capsule returns to terrace (v %.2f, y %.2f)" % [top,ped.position.y])
	print("Maremondo failures: ",failures)
	quit(1 if failures else 0)
