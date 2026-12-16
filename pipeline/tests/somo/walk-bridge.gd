extends SceneTree
var wm: WorldManager
func _initialize() -> void:
	call_deferred("run")
func ray(p:Vector3)->Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*.50,p-Vector3.UP*.35,1|2))
func run()->void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=435.
	wm._mid_radius=490.
	wm._unload_radius=570.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	wm.update_streaming(Vector3(3809,6,1526),true)
	for k in range(10):await physics_frame
	var path: Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("PEDESTRIAN_ROUTES"))).deck
	var fail:=0
	for side in [0,6]:
		var points := PackedVector3Array()
		for row: Array in path:
			var a: Array = row[side]
			points.append(Vector3(a[0],a[1],a[2]))
		if side==6:points.reverse()
		var start:=points[0]
		var hit:=ray(start)
		var ped := PedestrianController.new()
		root.add_child(ped)
		ped.set_active(true)
		ped.global_position=start+Vector3.UP*.05
		if hit.is_empty():fail+=1
		var ev:=InputEventKey.new()
		ev.keycode=KEY_W
		ev.physical_keycode=KEY_W
		ev.pressed=true
		Input.parse_input_event(ev)
		var index:=1
		var lost:=0
		var low:=100.
		for frame in range(16000):
			var p:=ped.global_position
			var target:=points[index]
			var v:=target-p
			v.y=0.
			if v.length()<.32:
				index+=1
				if index==points.size(): break
				target=points[index]
				v=target-p
			ped._cam_yaw=atan2(-v.x,-v.z)
			if frame>10 and not ped.is_on_floor(): lost+=1
			low=min(low,p.y)
			await physics_frame
		if index<points.size() or low<3.8 or lost>10:fail+=1
		print("FOOTWAY ",side," points=",index,"/",points.size()," unsupported ticks=",lost," minY=",low," final ",ped.global_position)
		ev.pressed=false
		Input.parse_input_event(ev)
		ped.queue_free()
		await physics_frame
	print("PEDESTRIAN failures ",fail)
	quit(fail)
