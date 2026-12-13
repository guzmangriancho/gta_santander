extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/BoleraMateoSmokeTest.gd
const HOME := Vector2i(21,10)
const FOCUS := Vector3(-3738,29,709)
var wm: WorldManager
var fails := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	if not ok: fails += 1
	print("PASS " if ok else "FAIL ", label)

func _load(where: Vector3) -> void:
	wm.update_streaming(where,true)
	for i in range(10): await physics_frame

func _jump(pressed: bool) -> void:
	var ev:=InputEventKey.new()
	ev.physical_keycode=KEY_SPACE
	ev.pressed=pressed
	Input.parse_input_event(ev)
	Input.flush_buffered_events()

func _route(points: PackedVector3Array, label: String, can_jump := false) -> Vector4:
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	var first := points[0]
	var state := root.world_3d.direct_space_state
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*1.5,first - Vector3.UP*3,7))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting surface: ", first)
		return Vector4.ZERO
	player.position = (hit.position as Vector3) + Vector3.UP*.043
	for k in range(10): await physics_frame
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var reached := 0
	var jumps := 0
	var stalled := 0
	var last := player.position
	var frames := 0
	for i in range(1, points.size()):
		var dest := Vector2(points[i].x,points[i].z)
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*190)+180
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .50:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if Vector2(player.position.x-last.x,player.position.z-last.z).length() < .008 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled == 24 and can_jump:
				_jump(true)
				jumps += 1
			elif stalled == 25:
				_jump(false)
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
			break
	_jump(false)
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames," jumps=",jumps)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,jumps)


func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func route_to(a:Vector3,b:Vector3,n:int) -> PackedVector3Array:
	var q:=PackedVector3Array()
	for i in range(n+1):q.append(a.lerp(b,float(i)/n))
	return q

func pair(points:PackedVector3Array, label:String, can_jump := false) -> void:
	var r:=await _route(points,label,can_jump)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse",can_jump)
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func item_count(ch:WorldChunk, prefix:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return str(a.get("id","")).begins_with(prefix)).size()

func stadium(x:float,y:float,z:float) -> Vector3:
	return Vector3(-3738.0+.9979255*x+.06438*z,y,709.0-.06438*x+.9979255*z)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(-3701.795000,29.765,694.193000),
		Vector3(-3701.751333,29.486,696.196333),
		Vector3(-3701.707667,29.227,698.199667),
		Vector3(-3701.664000,28.971,700.203000),
		Vector3(-3701.620000,28.748,702.206333),
		Vector3(-3701.576000,28.526,704.209667),
		Vector3(-3701.532000,28.208,706.213000),
		Vector3(-3701.488333,27.829,708.216667),
		Vector3(-3701.444667,27.458,710.220333),
		Vector3(-3701.401000,27.153,712.224000),
		Vector3(-3701.357000,26.848,714.227333),
		Vector3(-3701.313000,26.540,716.230667),
		Vector3(-3701.269000,26.198,718.234000),
		Vector3(-3701.225333,25.881,720.237333),
		Vector3(-3701.181667,25.706,722.240667),
		Vector3(-3701.138000,25.514,724.244000),
		Vector3(-3703.722500,25.217,724.467500),
		Vector3(-3706.307000,24.859,724.691000),
		Vector3(-3708.892000,24.502,724.915000),
		Vector3(-3711.477000,24.170,725.139000),
		Vector3(-3714.061500,24.007,725.362500),
		Vector3(-3716.646000,23.879,725.586000),
		Vector3(-3718.819000,23.836,725.773667),
		Vector3(-3720.992000,23.792,725.961333),
		Vector3(-3723.165000,23.670,726.149000),
		Vector3(-3725.338333,23.588,726.336667),
		Vector3(-3727.511667,23.437,726.524333),
		Vector3(-3729.685000,23.405,726.712000),
		Vector3(-3731.858000,23.507,726.899667),
		Vector3(-3734.031000,23.526,727.087333),
		Vector3(-3736.204000,23.648,727.275000),
		Vector3(-3738.318667,23.735,727.458333),
		Vector3(-3740.433333,23.681,727.641667),
		Vector3(-3742.548000,23.584,727.825000),
		Vector3(-3744.662333,23.579,728.008333),
		Vector3(-3746.776667,23.451,728.191667),
		Vector3(-3748.891000,23.572,728.375000),
		Vector3(-3751.005667,23.839,728.558333),
		Vector3(-3753.120333,24.112,728.741667),
		Vector3(-3755.235000,24.389,728.925000),
		Vector3(-3757.193000,24.655,729.094000),
		Vector3(-3759.151000,24.886,729.263000),
		Vector3(-3761.109000,25.056,729.432000),
		Vector3(-3763.067000,25.244,729.601000),
		Vector3(-3764.172000,25.446,727.692333),
		Vector3(-3765.277000,25.632,725.783667),
		Vector3(-3766.382000,25.883,723.875000),
		Vector3(-3767.487333,26.136,721.966333),
		Vector3(-3768.592667,26.332,720.057667),
		Vector3(-3769.698000,26.526,718.149000),
		Vector3(-3770.273000,26.835,715.214000),
		Vector3(-3770.848000,27.289,712.279000),
		Vector3(-3771.423000,27.717,709.343500),
		Vector3(-3771.998000,28.019,706.408000)
	]),"native end to end access",true)
	await pair(PackedVector3Array([
		Vector3(-3692.000000,30.883,683.728000),
		Vector3(-3693.993500,30.859,683.842000),
		Vector3(-3695.987000,30.812,683.956000),
		Vector3(-3698.064333,30.776,684.027333),
		Vector3(-3700.141667,30.735,684.098667),
		Vector3(-3702.219000,30.696,684.170000),
		Vector3(-3704.814500,30.712,684.260500),
		Vector3(-3707.410000,30.735,684.351000),
		Vector3(-3710.005500,30.753,684.441000),
		Vector3(-3712.601000,30.764,684.531000),
		Vector3(-3715.196500,30.741,684.621500),
		Vector3(-3717.792000,30.714,684.712000),
		Vector3(-3720.490500,30.678,684.564000),
		Vector3(-3723.189000,30.637,684.416000),
		Vector3(-3725.887000,30.590,684.268500),
		Vector3(-3728.585000,30.523,684.121000),
		Vector3(-3731.283500,30.441,683.973000),
		Vector3(-3733.982000,30.365,683.825000),
		Vector3(-3736.762500,30.290,683.413500),
		Vector3(-3739.543000,30.263,683.002000),
		Vector3(-3742.323500,30.255,682.590500),
		Vector3(-3745.104000,30.347,682.179000),
		Vector3(-3747.884500,30.351,681.767500),
		Vector3(-3750.665000,30.348,681.356000),
		Vector3(-3753.006333,30.305,681.106333),
		Vector3(-3755.347667,30.206,680.856667),
		Vector3(-3757.689000,30.164,680.607000),
		Vector3(-3760.030333,30.166,680.357333),
		Vector3(-3762.371667,30.169,680.107667),
		Vector3(-3764.713000,30.175,679.858000),
		Vector3(-3767.195667,30.182,679.721667),
		Vector3(-3769.678333,30.185,679.585333),
		Vector3(-3772.161000,30.189,679.449000),
		Vector3(-3774.285667,30.193,679.668000),
		Vector3(-3776.410333,30.196,679.887000),
		Vector3(-3778.535000,30.268,680.106000),
		Vector3(-3780.487000,30.359,680.708500),
		Vector3(-3782.439000,30.417,681.311000),
		Vector3(-3784.391000,30.490,681.913000),
		Vector3(-3786.343000,30.551,682.515000)
	]),"Gerardo Diego roadway",true)
	await pair(PackedVector3Array([
		Vector3(-3800.327000,31.066,741.473000),
		Vector3(-3801.681333,31.119,739.678333),
		Vector3(-3803.035667,31.313,737.883667),
		Vector3(-3804.390000,31.511,736.089000),
		Vector3(-3804.689500,31.653,734.092000),
		Vector3(-3804.989000,31.747,732.095000),
		Vector3(-3804.540000,31.892,729.874667),
		Vector3(-3804.091000,31.895,727.654333),
		Vector3(-3803.642000,31.906,725.434000),
		Vector3(-3803.496500,31.913,722.642000),
		Vector3(-3803.351000,31.919,719.850000),
		Vector3(-3803.563500,31.921,717.693000),
		Vector3(-3803.776000,31.921,715.536000),
		Vector3(-3804.335500,31.923,713.670000),
		Vector3(-3804.895000,31.921,711.804000),
		Vector3(-3804.772500,31.887,709.706000),
		Vector3(-3804.650000,31.835,707.608000),
		Vector3(-3803.714000,31.693,705.468500),
		Vector3(-3802.778000,31.551,703.329000),
		Vector3(-3800.672000,31.377,701.537000),
		Vector3(-3798.566000,31.265,699.745000),
		Vector3(-3796.460500,31.170,697.953500),
		Vector3(-3794.355000,31.069,696.162000),
		Vector3(-3792.349000,30.983,694.860500),
		Vector3(-3790.343000,30.879,693.559000),
		Vector3(-3788.337500,30.774,692.257500),
		Vector3(-3786.332000,30.584,690.956000),
		Vector3(-3784.354500,30.481,690.465500),
		Vector3(-3782.377000,30.408,689.975000),
		Vector3(-3780.400000,30.304,689.484000),
		Vector3(-3778.423000,30.205,688.993000),
		Vector3(-3775.506000,30.142,689.178500),
		Vector3(-3772.589000,30.103,689.364000),
		Vector3(-3769.672000,30.094,689.549000),
		Vector3(-3766.755000,30.086,689.734000),
		Vector3(-3764.415000,30.060,690.113333),
		Vector3(-3762.075000,29.986,690.492667),
		Vector3(-3759.735000,29.962,690.872000),
		Vector3(-3757.395333,29.912,691.251333),
		Vector3(-3755.055667,29.916,691.630667),
		Vector3(-3752.716000,29.876,692.010000),
		Vector3(-3750.376000,29.784,692.389000),
		Vector3(-3748.036000,29.709,692.768000),
		Vector3(-3745.696000,29.645,693.147000),
		Vector3(-3743.356000,29.572,693.526333),
		Vector3(-3741.016000,29.538,693.905667),
		Vector3(-3738.676000,29.514,694.285000),
		Vector3(-3736.412000,29.583,694.125000),
		Vector3(-3734.148000,29.676,693.965000),
		Vector3(-3731.884000,29.770,693.805000),
		Vector3(-3729.620000,29.866,693.645333),
		Vector3(-3727.356000,29.962,693.485667),
		Vector3(-3725.092000,30.059,693.326000),
		Vector3(-3722.828333,30.143,693.166000),
		Vector3(-3720.564667,30.228,693.006000),
		Vector3(-3718.301000,30.308,692.846000),
		Vector3(-3716.037000,30.316,692.686333),
		Vector3(-3713.773000,30.276,692.526667),
		Vector3(-3711.509000,30.252,692.367000),
		Vector3(-3709.245000,30.178,692.207000),
		Vector3(-3706.981000,30.132,692.047000),
		Vector3(-3704.717000,30.154,691.887000)
	]),"north sidewalk",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch: WorldChunk = wm._loaded_chunks[HOME]
		var ov: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
		_check(item_count(ch,"bolera_mateo_recinto")==1,"one assembled stadium")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no added street layers or loose facade overlays")
		var a:= stadium(-8,38,0); var b:=stadium(-8,22,0)
		var floor_hit:=item_at(a,b,7)
		_check(site_id(floor_hit)=="bolera_mateo_recinto" and absf(floor_hit.position.y-29.72)<.03,"court floor ID and elevation")
		var west:=item_at(stadium(-29.5,33,-8.15),stadium(-29.5,25,-8.15),7)
		_check(not west.is_empty() and site_id(west)=="","native terrain at west approach")
		var plinth:=item_at(stadium(1,26,11.5),stadium(1,26,9.25),4)
		_check(site_id(plinth)=="bolera_mateo_recinto" and plinth.normal.dot(Vector3(.0644,0,.9979))>.94,"south ground-level plinth collider")
		var endwall:=item_at(stadium(-28,32.9,-6),stadium(-23,32.9,-6),4)
		_check(site_id(endwall)=="bolera_mateo_recinto","brick gable collider")
		var door:=item_at(stadium(-27,31.,-8.16),stadium(-22,31.,-8.16),4)
		_check(door.is_empty(),"open west public doorway")
		await pair(PackedVector3Array([stadium(-29.52,28.27,-8.18),stadium(-28.61,28.52,-8.18),stadium(-27.61,28.83,-8.18),stadium(-26.52,29.20,-8.18),stadium(-25.44,29.56,-8.18),stadium(-23.83,29.72,-8.18),stadium(-21.4,29.72,-8.18),stadium(-19.53,29.72,-6.40),stadium(-19.53,29.72,-5.20),stadium(-19.53,29.72,-4.11),stadium(-19.53,29.72,-2.90),stadium(-19.53,29.72,-.64)]),"west approach to arena without jumping")
		await pair(PackedVector3Array([stadium(30.99,29.48,-8.18),stadium(29.80,29.57,-8.18),stadium(28.8,29.64,-8.18),stadium(27.65,29.72,-8.18),stadium(25.9,29.72,-8.18),stadium(22.5,29.72,-8.18),stadium(20.35,29.72,-7.35)]),"east approach to arena without jumping")
		await pair(PackedVector3Array([stadium(-10.5,29.72,1.8),stadium(-10.5,29.72,3.5),stadium(-10.5,29.72,4.53),stadium(-10.5,29.89,5.4),stadium(-10.5,30.2,6.17),stadium(-10.5,30.55,7.15),stadium(-10.5,30.87,8.03),stadium(-10.5,31.34,9.38),stadium(-10.5,31.34,10.00)]),"court to south concourse via the steps without jumping")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides whole stadium and original buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores stadium and original buildings")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"bolera_mateo_recinto")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"bolera_mateo_recinto")==1,"streaming reload without duplicates")
		_check(site_id(item_at(a,b,7))=="bolera_mateo_recinto","court collider restored after streaming")
	print("MATEO_RESULT failures=",fails)
	quit(1 if fails else 0)
