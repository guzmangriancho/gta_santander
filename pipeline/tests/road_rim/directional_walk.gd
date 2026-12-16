extends SceneTree
func _initialize() -> void:
 call_deferred("run")
static func at(v: Array) -> Vector3:
 return Vector3(v[0],v[1],v[2])
func run() -> void:
 var w := WorldManager.new()
 root.add_child(w)
 w.initialize(OS.get_environment("TEST_WORLD"))
 w._near_radius=305.; w._mid_radius=380.; w._unload_radius=460.; w._auto_facade_radius=0.; w._occlusion_enabled=false
 w.update_streaming(Vector3(-9494,58,3020),true)
 for a in range(8):await physics_frame
 var P: Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("WALK_ROUTE")))
 var failure:=0
 for direction in ["downhill","uphill"]:
  var ped:=PedestrianController.new()
  root.add_child(ped);ped.set_active(true);ped.set_physics_process(false)
  ped.position=at(P[0])+Vector3.UP*.30
  for w0 in range(42):
   await physics_frame
   ped.velocity=Vector3.DOWN*1.8
   ped.move_and_slide()
  print("WALK START ",direction,ped.position," floor ",ped.is_on_floor())
  var j:=1;var stalled:=0; var max_air:=0; var airtime:=0;var air_start:=ped.position.y;var max_drop:=0.;var gap_point:=Vector3.ZERO
  for tick in range(4000):
   await physics_frame
   var goal:=at(P[j]);var delta:=goal-ped.position;delta.y=0.
   if delta.length()<.27 and absf(goal.y-ped.position.y)<.58:
    j+=1;stalled=0
    if j>=P.size():break
    goal=at(P[j]);delta=goal-ped.position;delta.y=0.
   var old:=ped.position
   var horiz:=delta.normalized()*1.39
   ped.velocity=horiz+Vector3.UP*(0. if ped.is_on_floor() else ped.velocity.y-9.81/60.)
   ped.move_and_slide()
   if ped.is_on_floor() and (ped.position-old).length()<.014: ped._try_step_up(old,horiz/60.,horiz)
   if (ped.position-old).length()<.002:stalled+=1
   if ped.is_on_floor():airtime=0
   else:
    if airtime==0:air_start=old.y
    airtime+=1
    if airtime>max_air:max_air=airtime;gap_point=ped.position
    max_drop=max(max_drop,air_start-ped.position.y)
   if stalled>80:
    print("WALK BLOCK ",direction," at ",j," pos ",ped.position," target ",goal)
    for i in range(ped.get_slide_collision_count()):print(" collider ",ped.get_slide_collision(i).get_collider().name," n ",ped.get_slide_collision(i).get_normal())
    break
  print("WALK STEPS ",direction," ",j,"/",P.size()," final ",ped.position," max airborne frames ",max_air," largest airborne drop ",max_drop," longest gap at ",gap_point," final grounded ",ped.is_on_floor())
  if j<P.size() or max_air>22 or max_drop>.32 or not ped.is_on_floor():failure+=1
  ped.queue_free();await physics_frame
  P.reverse()
 quit(1 if failure else 0)
