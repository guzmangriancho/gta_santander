extends SceneTree
const SITE:=Vector3(2650,2,-238)
const HOME:=Vector2i(34,12)
var fails:=0
var wm:WorldManager
func _initialize()->void:
	call_deferred("_run")
func check(ok:bool,label:String)->void:
	if not ok:fails+=1
	print("PASS " if ok else "FAIL ",label)
func load_at(q:Vector3)->void:
	wm.update_streaming(q,true)
	for i in range(10):await physics_frame
func floor_at(q:Vector3,mask:int)->Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(q+Vector3.UP*14,q-Vector3.UP*14,mask))
func id_of(h:Dictionary)->String:
	return "" if h.is_empty() else str(h.collider.get_meta("placed_item",{}).get("id",""))
func count()->int:
	if not wm._loaded_chunks.has(HOME):return 0
	return wm._loaded_chunks[HOME].get_placed_zone_items().filter(func(a:Dictionary)->bool:return a.get("id","")=="pena_horadada").size()
func _run()->void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=420;wm._mid_radius=480;wm._unload_radius=550;wm._auto_facade_radius=0
	await load_at(SITE)
	check(count()==1,"malla única en la celda de la peña")
	for p:Vector3 in [Vector3(2648.1,2,-229.2),Vector3(2655.88,1.2,-242.67),Vector3(2650.8,2,-233.6)]:
		var h:=floor_at(p,4)
		check(id_of(h)=="pena_horadada" and h.position.y>.8,"soporte físico sobre mar %s %s" % [p,h.get("position")])
	for p:Vector3 in [Vector3(2654,0,-239.3),Vector3(2658,0,-230),Vector3(2641,0,-235)]:
		check(id_of(floor_at(p,4))!="pena_horadada","canal y aguas abiertas %s" % p)
	var bed:=floor_at(Vector3(2650.8,2,-233.6),1)
	check(not bed.is_empty() and absf(float(bed.get("position",Vector3.ZERO).y)+6.0)<.03,"fondo nativo a -6 m, sin elevar el agua")
	wm.reload_asset_zones(); await physics_frame
	check(count()==1,"recarga sin duplicados")
	await load_at(Vector3(2597,13,-482))
	check(count()==1,"peña disponible desde la costa de la Magdalena")
	await load_at(Vector3(-1700,25,-300))
	check(count()==0,"descarga lejos de la bahía")
	await load_at(SITE)
	check(count()==1 and id_of(floor_at(Vector3(2650.8,2,-233.6),4))=="pena_horadada","la peña vuelve con su colisión")
	print("HORADADA_RESULT failures=",fails)
	quit(1 if fails else 0)
