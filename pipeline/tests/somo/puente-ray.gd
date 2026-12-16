extends SceneTree
func _initialize() -> void:
	call_deferred("run")
func ray(a:Vector3,b:Vector3,m:int=3)->Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(a,b,m))
func vec(a:Array)->Vector3:
	return Vector3(a[0],a[1],a[2])
func run()->void:
	var wm:=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._occlusion_enabled=false
	wm._auto_facade_radius=0.
	wm.update_streaming(Vector3(3809,6,1526),true)
	for k in range(14): await physics_frame
	var o:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("BRIDGE_QA")))
	var bad:=0
	var m:=0.
	for row:Array in o.deck:
		for a:Array in row:
			var p:=vec(a)
			var h:=ray(p+Vector3.UP*.36,p-Vector3.UP*.26)
			if h.is_empty() or not String(h.collider.name).begins_with("ColRoads"):
				bad+=1
				if bad<=16:print("DECK MISS ",p," ",h)
			else: m=maxf(m,absf(h.position.y-p.y))
	print("DECK ",o.deck.size()*7," points missing=",bad," diffMax=",m)
	for a:Array in o.free_bays:
		var p:=vec(a)
		var h:=ray(Vector3(p.x,.4,p.z),Vector3(p.x,-8,p.z),1)
		var b:=ray(Vector3(p.x,.4,p.z),p+Vector3.UP*.7,1)
		if h.is_empty() or h.position.y>-.38 or b.is_empty() or b.position.y<2.4:bad+=1
		print("BAY ",p.x," bed ",h.get("position")," soffit ",b.get("position"))
	print("SOMO bridge fail ",bad)
	quit(mini(bad,1))
