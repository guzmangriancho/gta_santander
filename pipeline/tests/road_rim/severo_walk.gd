extends SceneTree
var wm: WorldManager
func _initialize() -> void:
	call_deferred("run")
func xyz(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])
func run() -> void:
	var data: Dictionary=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("PEDESTRIAN_ROUTES")))
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=480.
	wm._mid_radius=550.
	wm._unload_radius=670.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	wm.update_streaming(xyz(data.focus),true)
	for k in range(10):await physics_frame
	var fails:=0
	for side in range(data.routes.size()):
		for reverse in [false,true]:
			var points:=PackedVector3Array()
			for a in data.routes[side]:points.append(xyz(a))
			if reverse:points.reverse()
			var ped:=PedestrianController.new()
			root.add_child(ped)
			ped.set_active(true)
			ped.global_position=points[0]+Vector3.UP*.09
			var ev:=InputEventKey.new()
			ev.keycode=KEY_W
			ev.physical_keycode=KEY_W
			ev.pressed=true
			Input.parse_input_event(ev)
			var index:=1
			var lost:=0
			var err:=0.
			for frame in range(22000):
				var p:=ped.global_position
				var v:=points[index]-p
				v.y=0.
				if v.length()<.32:
					err=maxf(err,absf(p.y-points[index].y))
					index+=1
					if index==points.size():break
					v=points[index]-p
					v.y=0.
				ped._cam_yaw=atan2(-v.x,-v.z)
				if frame>10 and not ped.is_on_floor(): lost+=1
				await physics_frame
			if index<points.size() or lost>10 or err>.5:fails+=1
			print("FOOTWAY ",side," reverse=",reverse," points=",index,"/",points.size()," unsupported=",lost," maxYError=",err," final=",ped.global_position," target=",points[mini(index,points.size()-1)])
			ev.pressed=false
			Input.parse_input_event(ev)
			ped.queue_free()
			await physics_frame
	print("PEDESTRIAN failures=",fails)
	quit(fails)
