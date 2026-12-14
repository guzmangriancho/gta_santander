extends SceneTree
const SITE:=Vector3(2653.6,1.5,-240.3)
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
func hit(q:Vector3,dest:Vector3,mask:int)->Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(q,dest,mask))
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
	check(count()==1,"una malla histórica")
	var axis:=Vector3(.684,0,-.729)
	var across:=Vector3(.729,0,.684)
	var mid:=Vector3(2653.55,0,-239.9)
	for along:float in [-1.6,-.65,0.0,.85,1.75]:
		var q:=mid+axis*along
		var h:=hit(q+Vector3.UP*10,q+Vector3.DOWN*2,4)
		check(id_of(h)=="pena_horadada" and h.position.y>1.8,"corona y arranques en roca %s" % along)
	for across_dir:float in [-1.,1.]:
		var q:=mid+Vector3.UP*.65
		check(hit(q+across*2.4*across_dir,q-across*2.4*across_dir,4).is_empty(),"vano libre cerca del mar en sentido %s" % across_dir)
		q.y=1.83
		check(id_of(hit(q+across*2.4*across_dir,q-across*2.4*across_dir,4))=="pena_horadada","dintel sólido en sentido %s" % across_dir)
	for q in [Vector3(2648.1,2,-229.2),Vector3(2655.88,1.2,-242.67),Vector3(2650.8,2,-233.6)]:
		var h:=hit(q+Vector3.UP*14,q+Vector3.DOWN*14,4)
		check(id_of(h)=="pena_horadada" and h.position.y>.8,"roca y baliza conservadas %s" % q)
	var bed:=hit(Vector3(2650.8,16,-233.6),Vector3(2650.8,-12,-233.6),1)
	check(not bed.is_empty() and absf(float(bed.get("position",Vector3.ZERO).y)+6.0)<.03,"fondo nativo")
	await load_at(Vector3(2597,13,-482))
	check(count()==1,"visible desde la costa de la Magdalena")
	wm.reload_asset_zones(); await physics_frame
	check(count()==1,"recarga sin duplicados")
	await load_at(Vector3(-1700,25,-300))
	check(count()==0,"descarga")
	await load_at(SITE)
	check(count()==1,"recarga")
	print("ARCO_RESULT failures=",fails)
	quit(1 if fails else 0)
