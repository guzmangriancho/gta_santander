extends SceneTree
## godot --headless --path game --script res://scripts/tests/SardineroSmokeTest.gd

const CENTER := Vector3(652.729,0.0,-1575.075)
const U := Vector3(.93238,0,-.36147)
const V := Vector3(.36147,0,.93238)

var failures: int = 0

func _initialize() -> void:
	call_deferred("_test")

func _p(u: float, y: float, v: float) -> Vector3:
	return CENTER + U*u + V*v + Vector3.UP*y

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", message)

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var evt := InputEventKey.new()
	evt.pressed = true
	evt.keycode = KEY_7
	w._unhandled_input(evt)
	_check(w._last_spot_idx == 6 and w._car.global_position.distance_to(Vector3(570,9,-1543.5)) < 3.0, "7 teleports to west frontage")
	evt.shift_pressed = true
	w._unhandled_input(evt)
	for i in range(55):
		await physics_frame
	_check(w._mode == WorldRoot.ControlMode.MODE_PEDESTRIAN and w._pedestrian.is_on_floor(), "Shift+7 spawns a grounded pedestrian")
	_check(absf(w._pedestrian.global_position.y - 8.10) < .08, "pedestrian stands at pitch height (%.3f)" % w._pedestrian.global_position.y)
	var wm: WorldManager = w._world_mgr
	var ch: WorldChunk = wm._loaded_chunks[Vector2i(30,15)]
	var stadium: Node3D = ch.get_node("CamposDeSportElSardinero")
	var mm: MultiMeshInstance3D = stadium.get_node("Butacas")
	_check(mm.multimesh.instance_count >= 15000 and mm.visible,"stadium streamed; %d instanced seats" % mm.multimesh.instance_count)
	var state := w.get_world_3d().direct_space_state
	var samples := [[0.0,0.0,8.10,"centre spot"],[-17.0,43.0,8.10,"south half"],[-17.0,-43.0,8.10,"north half"],[38.2,-17.0,7.23,"east moat"],[38.2,0.0,8.10,"moat bridge"],[46.0,5.0,10.64,"east lower terrace"],[-64.0,0.0,8.24,"west access floor"]]
	for test: Array in samples:
		var q := PhysicsRayQueryParameters3D.create(_p(test[0],19.0,test[1]),_p(test[0],5.0,test[1]),1 | 4)
		var hit := state.intersect_ray(q)
		var h := float(hit["position"].y) if not hit.is_empty() else -90.0
		var on_stadium: bool = not hit.is_empty() and str(hit["collider"].name) == "ColElSardinero"
		_check(on_stadium and absf(h-float(test[2])) < .13, "%s: %.3f" % [test[3],h])
	var q := PhysicsRayQueryParameters3D.create(_p(-73.0,9.20,0.0),_p(-42.0,9.20,0.0),4)
	_check(state.intersect_ray(q).is_empty(), "west access clear of old extrusion")
	q = PhysicsRayQueryParameters3D.create(_p(-73.0,9.20,7.0),_p(-42.0,9.20,7.0),4)
	var side := state.intersect_ray(q)
	_check(not side.is_empty() and str(side["collider"].name) == "ColElSardinero", "facade has a solid wall beside entrance")
	wm.toggle_layer("buildings")
	_check(not stadium.visible, "F1 hides the model with buildings")
	wm.toggle_layer("buildings")
	ch.set_collisions_enabled(false)
	_check(not stadium.has_node("ColElSardinero"), "chunk disable removes stadium collider")
	ch.set_collisions_enabled(true)
	var collider := stadium.get_node("ColElSardinero")
	wm.reload_asset_zones()
	_check(stadium.get_node("ColElSardinero") == collider, "F5 preserves a single collider")
	wm.update_streaming(Vector3(-11582,100,1139),true)
	await process_frame
	await process_frame
	_check(not is_instance_valid(stadium), "stadium unloads with the original chunk")
	wm.update_streaming(CENTER,true)
	await process_frame
	ch = wm._loaded_chunks[Vector2i(30,15)]
	_check(ch.has_node("CamposDeSportElSardinero/ColElSardinero"), "stadium reloads with the original chunk")
	print("Stadium failures: ",failures)
	quit(1 if failures else 0)
