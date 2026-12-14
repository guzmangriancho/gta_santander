extends SceneTree
var failed := 0
const SITE := Vector3(-6146.,19.,-1879.)
func _initialize() -> void:
	call_deferred("_run")
func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	failed += int(not ok)
func hit(st: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, mask: int) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(a,b,mask)
	q.hit_back_faces = true
	return st.intersect_ray(q)
func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 270.
	wm._mid_radius = 280.
	wm._unload_radius = 450.
	var parcel := Vector3(-5942.,8.,-1810.)
	wm.update_streaming(parcel,true)
	for i in range(5): await physics_frame
	var chunk := wm._loaded_chunks.get(Vector2i(17,15)) as WorldChunk
	check(chunk != null,"island parcel streams")
	if chunk == null:
		quit(1)
		return
	var n := 0
	for item: Dictionary in chunk.get_placed_zone_items():
		if item.get("id") == "virgen_del_mar_capilla" and item.get("collision_asset_id") == "virgen_del_mar_capilla_colision" and item.get("is_building"):
			n += 1
	check(n==1,"one chapel and one collision asset")
	var st := root.world_3d.direct_space_state
	var roof := hit(st,SITE+Vector3.UP*24.,SITE,4)
	check(not roof.is_empty() and roof.position.y>26. and roof.position.y<29.,"hipped roof has collision")
	var wall := hit(st,Vector3(-6132,21.5,-1853),Vector3(-6146,21.5,-1879),4)
	check(not wall.is_empty(),"approach does not pass through chapel wall")
	var feet := hit(st,SITE+Vector3.UP*22.,SITE-Vector3.UP*20.,1)
	check(not feet.is_empty() and absf(feet.position.y-18.25)<.65,"underlying terrain remains native")
	check(is_zero_approx(wm._overview._sea_mi.position.y),"sea datum unchanged")
	wm.update_streaming(Vector3(-200.,8.,80.),true)
	for i in range(5): await physics_frame
	check(hit(st,SITE+Vector3.UP*24.,SITE,4).is_empty(),"chapel collision streams out")
	quit(0 if failed==0 else 1)
