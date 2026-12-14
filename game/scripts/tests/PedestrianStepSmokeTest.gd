extends SceneTree
## Run with --headless --fixed-fps 120 --script res://scripts/tests/PedestrianStepSmokeTest.gd.
var failures := 0

func _initialize() -> void: call_deferred("run")

func block(where: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = 2
	var collider := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	collider.shape = box
	body.add_child(collider)
	root.add_child(body)
	body.position = where
	return body

func key(pressed: bool, code: Key = KEY_W) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)
	Input.flush_buffered_events()

func trial(label: String, height: float, expect_cross: bool, overhead: bool = false, yaw: float = 0., sprint: bool = false) -> void:
	var objects: Array[StaticBody3D] = [block(Vector3(0.,-.15,0.), Vector3(8.,.3,12.))]
	objects.append(block(Vector3(0.,height*.5,-2.), Vector3(4.,height,4.)))
	if overhead: objects.append(block(Vector3(0.,2.0,.15),Vector3(4.,.32,1.5)))
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	player.teleport_to(Vector3(0.,0.,1.3),yaw)
	for i in range(20): await physics_frame
	var peak := 0.
	if sprint: key(true, KEY_SHIFT)
	key(true)
	for i in range(360):
		await physics_frame
		peak = maxf(peak,player.position.y)
		if player.position.z < -1.: break
	key(false)
	if sprint: key(false, KEY_SHIFT)
	var pass_test := (player.position.z < -1. and absf(player.position.y-height)<.065 if expect_cross else player.position.z > -.04 and peak < .13) and player.is_on_floor()
	print("PASS " if pass_test else "FAIL ", label, " pos=",player.position," peak=",peak)
	if not pass_test: failures += 1
	player.queue_free()
	for body in objects: body.queue_free()
	for i in range(3): await physics_frame

func jump_trial() -> void:
	var ground := block(Vector3(0.,-.15,0.), Vector3(8.,.3,12.))
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player.teleport_to(Vector3(0.,0.,1.3),0.)
	for i in range(20): await physics_frame
	key(true, KEY_SPACE)
	await physics_frame
	await physics_frame
	key(false, KEY_SPACE)
	var peak := 0.
	for i in range(180):
		await physics_frame
		peak=maxf(peak,player.position.y)
	var pass_test := peak > .9 and peak < 1.15 and player.is_on_floor()
	print("PASS " if pass_test else "FAIL ", "normal jump and return, peak=",peak)
	if not pass_test: failures += 1
	player.queue_free()
	ground.queue_free()

func run() -> void:
	await trial("22 cm curb", .22,true)
	await trial("15 cm curb", .15,true)
	await trial("22 cm curb approached diagonally", .22,true,false,.45)
	await trial("22 cm curb at sprint", .22,true,false,0.,true)
	await trial("29 cm obstacle", .29,false)
	await trial("2 m wall approached diagonally", 2.,false,false,.25)
	await trial("35 cm obstacle", .35,false)
	await trial("2 m wall", 2.,false)
	await trial("22 cm curb under low ceiling", .22,false,true)
	await jump_trial()
	print("STEP_UP failures=",failures)
	quit(1 if failures else 0)
