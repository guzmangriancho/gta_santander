extends SceneTree
const SITE := Vector3(2365.,0.,503.)
const ANGLE := deg_to_rad(22.8)
var failures := 0
func _initialize() -> void:
	call_deferred("_run")
func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)
func here(x: float,y: float,z: float) -> Vector3:
	return SITE+Vector3(x*cos(ANGLE)-z*sin(ANGLE),y,x*sin(ANGLE)+z*cos(ANGLE))
func hit(st: PhysicsDirectSpaceState3D, a: Vector3,b: Vector3,mask: int) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(a,b,mask)
	q.hit_back_faces = true
	return st.intersect_ray(q)
func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 270.
	wm._mid_radius = 280.
	wm._unload_radius = 490.
	wm.update_streaming(SITE,true)
	for i in range(5): await physics_frame
	var chunk := wm._loaded_chunks.get(Vector2i(34,10)) as WorldChunk
	check(chunk != null,"Tricio chunk streams")
	if chunk == null:
		quit(1)
		return
	var found := 0
	for item: Dictionary in chunk.get_placed_zone_items():
		if item.get("id")=="puntal_tricio" and item.get("collision_asset_id")=="puntal_tricio_colision": found+=1
	check(found==1,"one kiosk and one collision asset")
	var native := false
	for body: StaticBody3D in chunk._collider_bodies:
		native = native or body.name == "ColBuildings"
	check(not native,"no duplicate generic Catastro collision")
	var st := root.world_3d.direct_space_state
	var roof := hit(st,here(0,12,0),here(0,4,0),4)
	check(not roof.is_empty() and roof.position.y>5.8 and roof.position.y<6.4,"awning has collision, old roof gone")
	var deck := hit(st,here(0,4,4.7),here(0,2,4.7),4)
	check(not deck.is_empty() and absf(deck.position.y-3.21)<0.02,"walkable deck")
	var step := hit(st,here(.3,4,6.50),here(.3,2.1,6.50),4)
	var terrain := hit(st,here(.3,4,6.75),here(.3,2.1,6.75),1)
	check(not step.is_empty() and not terrain.is_empty() and absf(step.position.y-terrain.position.y)<.32,"lowest step meets native sand")
	check(hit(st,here(0,4.1,5.7),here(0,4.1,3.55),4).is_empty(),"guest approach under awning remains open")
	check(not hit(st,here(-.55,4.5,.8),here(-.55,4.5,-2.8),4).is_empty(),"service wall stops player")
	wm.update_streaming(Vector3(-200.,8.,80.),true)
	for i in range(5): await physics_frame
	check(hit(st,here(0,12,0),here(0,3,0),4).is_empty(),"kiosk collision streams out")
	quit(0 if failures==0 else 1)
