extends SceneTree
## Private period set and cover-camera test. No voice, final footage or title baked into the scene.
const Day := preload("res://scripts/world/SantanderDaylight.gd")
const Turf := "assets/biblioteca/local/centro/pereda/texturas/jardines_geometria/cesped/cesped_albedo.png"
const Stone := "assets/biblioteca/comun/texturas/fachadas/piedra_clara_hitos/piedra_clara_hitos_albedo.png"
const Terra := "assets/biblioteca/comun/texturas/cubiertas/tex_teja_atlantica/tex_teja_atlantica_albedo.png"
const Anchor := Vector3(1121.0,57.47,-609.0)
var setpiece: Node3D
var vp: SubViewport
var cam: Camera3D
var shades: Dictionary = {}
var hero: Node3D
var jug: Node3D

func _initialize() -> void:
	call_deferred("run")

func material(hex: String, file: String = "", tile: float = 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color.html(hex)
	m.roughness = .89
	if not file.is_empty():
		var image := Image.load_from_file(WorldDataLoader.resolve_repo_path(file))
		if not image.is_empty():
			m.albedo_texture = ImageTexture.create_from_image(image)
			m.uv1_triplanar = true
			m.uv1_scale = Vector3.ONE * tile
	return m

func node(group: Node, name_text: String, position: Vector3) -> Node3D:
	var n := Node3D.new()
	n.name = name_text
	group.add_child(n)
	n.position = position
	return n

func mesh(group: Node3D, name_text: String, position: Vector3, model: Mesh, mat: Material) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.name = name_text
	n.mesh = model
	n.material_override = mat
	group.add_child(n)
	n.position = position
	return n

func block(group:Node3D, label:String, position:Vector3, size:Vector3, mat:Material) -> MeshInstance3D:
	var shape := BoxMesh.new()
	shape.size = size
	return mesh(group,label,position,shape,mat)

func roundpart(group:Node3D,label:String,p:Vector3,h:float,low:float,high:float,mat:Material) -> MeshInstance3D:
	var shape := CylinderMesh.new()
	shape.height=h
	shape.bottom_radius=low
	shape.top_radius=high
	shape.radial_segments=12
	return mesh(group,label,p,shape,mat)

func timber(group:Node3D,label:String,a:Vector3,b:Vector3,width:float,depth:float,mat:Material) -> MeshInstance3D:
	var piece := block(group,label,(a+b)*.5,Vector3(width,depth,a.distance_to(b)),mat)
	if absf((a-b).normalized().dot(Vector3.UP)) < .99:
		piece.look_at(group.to_global(b), group.global_basis.y.normalized())
	else:
		piece.look_at(group.to_global(b), group.global_basis.x.normalized())
	return piece

func roof(group:Node3D,x:float,z:float,width:float,length:float,eaves:float,rise:float) -> void:
	var h:=width*.5
	var tilt:=atan2(rise,h)
	for side:float in [-1.0,1.0]:
		var slope:=block(group,"Faldon",Vector3(x+side*h*.5,eaves+rise*.5,z),Vector3(sqrt(h*h+rise*rise),.19,length),shades.tile)
		slope.rotation.z=-side*tilt
	block(group,"Cumbrera",Vector3(x,eaves+rise,z),Vector3(.16,.19,length+.03),shades.tile)

func opening(group:Node3D,x:float,width:float,rise:float,spring:float,tall:float,z:float) -> void:
	var r:=width*.5
	var outer:=r+.22
	for side:float in [-1.0,1.0]:
		block(group,"Jamba",Vector3(x+side*(r+.11),spring*.5,z),Vector3(.22,spring,.55),shades.stone)
	for j in range(16):
		var a:=PI*float(j)/16.0
		var b:=PI*float(j+1)/16.0
		var v:=PackedVector3Array([
			Vector3(x+cos(a)*r,spring+sin(a)*rise,z-.245),Vector3(x+cos(b)*r,spring+sin(b)*rise,z-.245),
			Vector3(x+cos(b)*outer,spring+sin(b)*(rise+.19),z-.245),Vector3(x+cos(a)*outer,spring+sin(a)*(rise+.19),z-.245),
			Vector3(x+cos(a)*r,spring+sin(a)*rise,z+.245),Vector3(x+cos(b)*r,spring+sin(b)*rise,z+.245),
			Vector3(x+cos(b)*outer,spring+sin(b)*(rise+.19),z+.245),Vector3(x+cos(a)*outer,spring+sin(a)*(rise+.19),z+.245)])
		var st:=SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for idx in [0,1,2,0,2,3,4,6,5,4,7,6,0,4,5,0,5,1,2,6,7,2,7,3,1,5,6,1,6,2,3,7,4,3,4,0]: st.add_vertex(v[idx])
		st.generate_normals()
		mesh(group,"Dovela",Vector3.ZERO,st.commit(),shades.stone if j%4 else shades.trim)
		var filler:=SurfaceTool.new(); filler.begin(Mesh.PRIMITIVE_TRIANGLES)
		var xx1:=x+cos(a)*outer;var xx2:=x+cos(b)*outer
		var aa1:=spring+sin(a)*(rise+.19);var aa2:=spring+sin(b)*(rise+.19)
		var top:=spring+rise+.19
		for side:float in [-.244,.244]:
			var pts=[Vector3(xx1,aa1,z+side),Vector3(xx2,aa2,z+side),Vector3(xx2,top,z+side),Vector3(xx1,top,z+side)]
			var tris: Array = [0,1,2,0,2,3] if side>0 else [0,2,1,0,3,2]
			for idx in tris:filler.add_vertex(pts[idx])
		filler.generate_normals()
		mesh(group,"Plemento",Vector3.ZERO,filler.commit(),shades.wall)
	block(group,"Entablamento_solido",Vector3(x,(spring+rise+.18+tall)*.5,z),Vector3(width+.45,tall-spring-rise-.18,.54),shades.wall)

func chapel() -> void:
	var cap := node(setpiece,"Ermita_1848_silueta_fotografica",Vector3(1.7,.45,-3.4))
	cap.rotation_degrees.y=-14.0
	block(cap,"Plinto",Vector3(0,-.23,-2.7),Vector3(8.25,.55,9.0),shades.stone)
	block(cap,"Frente_izquierda",Vector3(-3.72,1.97,1.65),Vector3(.54,3.94,.54),shades.wall)
	block(cap,"Frente_centro",Vector3(0,1.97,1.65),Vector3(.48,3.94,.54),shades.wall)
	block(cap,"Pilastron_visible",Vector3(3.75,1.97,1.65),Vector3(.67,3.94,.69),shades.trim)
	opening(cap,-1.87,3.05,1.25,1.73,3.96,1.65)
	opening(cap,1.87,3.05,1.25,1.73,3.96,1.65)
	block(cap,"Pared_lateral_izquierda",Vector3(-3.77,1.89,-2.72),Vector3(.48,3.78,8.32),shades.wall)
	block(cap,"Pared_lateral_derecha",Vector3(3.77,1.68,-2.72),Vector3(.48,3.36,8.32),shades.wall)
	block(cap,"Pared_al_fondo",Vector3(0,1.92,-6.72),Vector3(7.9,3.84,.49),shades.wall)
	var lun := node(cap,"Luneto_lateral",Vector3(3.78,0,-3.45))
	lun.rotation_degrees.y=90
	opening(lun,0,2.05,.79,2.35,3.96,0)
	block(cap,"Sombra_bajo_portico",Vector3(0,1.82,-.35),Vector3(7.32,3.65,.31),shades.dark)
	block(cap,"Friso",Vector3(0,3.88,-2.52),Vector3(8.32,.20,8.87),shades.trim)
	roof(cap,0,-2.50,8.54,9.05,4.01,1.12)
	var bell := node(cap,"Espadana_baja",Vector3(0,4.88,-2.85))
	opening(bell,0,.63,.32,.41,1.0,0.)
	roundpart(bell,"Campana",Vector3(0,.57,-.02),.27,.22,.09,shades.iron)
	for lx in range(-25,26):
		var x:=float(lx)*.143
		block(cap,"Barrote",Vector3(x,.53,1.99),Vector3(.023,1.06,.023),shades.iron)
	for h:float in [.23,.85]: block(cap,"Riel",Vector3(0,h,1.99),Vector3(7.26,.034,.031),shades.iron)

func tavern() -> void:
	var tav := node(setpiece,"Fondin_cerca_de_la_ermita_ubicacion_dramatizada",Vector3(-4.42,.39,4.1))
	tav.rotation_degrees.y=8.0
	block(tav,"Lado",Vector3(-1.85,1.42,-1.40),Vector3(.39,2.84,3.10),shades.stone)
	block(tav,"Frente_lejano",Vector3(-1.23,1.51,.0),Vector3(1.38,3.02,.49),shades.wall)
	block(tav,"Frente_cercano",Vector3(.76,1.51,0),Vector3(.30,3.02,.49),shades.wall)
	block(tav,"Cargadero",Vector3(.06,2.30,.07),Vector3(1.27,.29,.48),shades.wood)
	block(tav,"Interior",Vector3(-.43,1.15,-1.69),Vector3(2.75,2.30,.23),shades.dark)
	for x:float in [-.54,.53]:block(tav,"Poste_umbral",Vector3(x,1.08,.26),Vector3(.11,2.15,.13),shades.wood)
	for y:float in [.85,1.36]:block(tav,"Estante_del_fondin",Vector3(-.63,y,-1.53),Vector3(1.86,.063,.23),shades.wood)
	for x:float in [-1.13,-.71,.02]:roundpart(tav,"Loza_estante",Vector3(x,1.48,-1.49),.23,.083,.071,shades.jar)
	block(tav,"Umbral",Vector3(-.07,.025,.14),Vector3(1.55,.062,.64),shades.stone)
	roof(tav,-.56,-1.40,3.12,3.55,2.74,.77)
	block(tav,"Mesa_tablas",Vector3(.83,.91,1.03),Vector3(1.15,.08,.63),shades.wood)
	for x:float in [.35,1.31]:
		for z:float in [.81,1.25]: block(tav,"Pata_mesa",Vector3(x,.46,z),Vector3(.081,.91,.083),shades.wood)
	jug=node(tav,"Jarra_de_barro",Vector3(.67,.95,1.02))
	roundpart(jug,"Base",Vector3(0,.046,0),.092,.089,.138,shades.jar)
	roundpart(jug,"Cuerpo",Vector3(0,.144,0),.106,.139,.130,shades.jar)
	roundpart(jug,"Hombro",Vector3(0,.235,0),.079,.130,.068,shades.jar)
	roundpart(jug,"Cuello",Vector3(0,.295,0),.059,.069,.078,shades.jar)
	roundpart(jug,"Boca",Vector3(0,.333,0),.017,.089,.090,shades.jar)
	roundpart(jug,"Hueco",Vector3(0,.343,0),.004,.063,.062,shades.dark)
	for p:Array in [[Vector3(.068,.299,0),Vector3(.154,.281,0)],[Vector3(.154,.281,0),Vector3(.170,.22,0)],[Vector3(.170,.22,0),Vector3(.130,.172,0)]]:
		timber(jug,"Asa",p[0],p[1],.032,.029,shades.jar)
	roundpart(tav,"Vaso_bajo",Vector3(1.24,.987,1.18),.09,.046,.063,shades.stone)
	roundpart(tav,"Boca_vaso",Vector3(1.24,1.034,1.18),.004,.048,.048,shades.dark)
	var barrel:=node(tav,"Barril_madera",Vector3(-.92,0,.83))
	roundpart(barrel,"Cuerpo",Vector3(0,.39,0),.78,.275,.278,shades.wood)
	for h:float in [.12,.37,.65]:roundpart(barrel,"Aro",Vector3(0,h,0),.031,.287,.287,shades.iron)

func cast_member(file:String,p:Vector3,yaw:float,scale_by:float) -> Node3D:
	var art:=GLTFDocument.new()
	var state:=GLTFState.new()
	var path:=ProjectSettings.globalize_path("res://episode26/cast/"+file+".glb")
	if art.append_from_file(path,state)!=OK: return null
	var actor:= art.generate_scene(state) as Node3D
	setpiece.add_child(actor)
	actor.position=p; actor.rotation_degrees.y=yaw; actor.scale=Vector3.ONE*scale_by
	return actor

func pose_actor(actor:Node3D, names:Array, angles:Array) -> void:
	for i in names.size():
		var bone:= actor.find_child(names[i],true,false) as Node3D
		if bone != null: bone.rotation_degrees+=angles[i]


func pose_arm(actor:Node3D, side:int, target:Vector3) -> void:
	var upper:=actor.find_child("Hombro"+str(side),true,false) as Node3D
	var lower:=actor.find_child("Codo"+str(side),true,false) as Node3D
	var hand:=actor.find_child("Mano"+str(side),true,false) as Node3D
	if not upper or not lower or not hand:return
	var s:=upper.position;var er:=lower.position;var wr:=hand.position
	var l1:=s.distance_to(er);var l2:=er.distance_to(wr)
	var w:=actor.to_local(target)
	var axis:=(w-s).normalized()
	var reach:=clampf(s.distance_to(w),.10,l1+l2-.008)
	w=s+axis*reach
	var bend:=Vector3(float(side)*.29,-1.,.02)
	bend=(bend-axis*bend.dot(axis)).normalized()
	var along:=(l1*l1+reach*reach-l2*l2)/(2.0*reach)
	var elbow:=s+axis*along+bend*sqrt(maxf(.001,l1*l1-along*along))
	upper.quaternion=Quaternion((er-s).normalized(),(elbow-s).normalized())
	lower.position=elbow;lower.quaternion=Quaternion((wr-er).normalized(),(w-elbow).normalized())
	hand.position=w;hand.quaternion=lower.quaternion

func run() -> void:
	var fast:=OS.get_cmdline_user_args().has("fast")
	vp=SubViewport.new();vp.size=Vector2i(432,768) if fast else Vector2i(1080,1920)
	vp.render_target_update_mode=SubViewport.UPDATE_DISABLED;vp.own_world_3d=true
	root.add_child(vp)
	setpiece=node(vp,"Miranda_epoca",-Anchor)
	var period:=node(setpiece,"Actuacion_y_decorado",Anchor)
	var abs_tile:=WorldDataLoader.resolve_repo_path("data/processed/world/chunks/c_31_13/terrain_mesh.bin")
	var lab_mesh:=WorldDataLoader.load_terrain_mesh(abs_tile,WorldDataLoader.build_grid_indices(101,101))
	var turf:=material("a9a184",Turf,.33)
	mesh(setpiece,"Terreno_GTA_IGN_c_31_13",Vector3(1058,0,-810),lab_mesh,turf)
	setpiece=period
	shades={
		"wall":material("c1a786",Stone,1.05),"trim":material("bb9973",Stone,1.1),"stone":material("ac9579",Stone,1.3),
		"tile":material("ae704d",Terra,1.1),"dark":material("49413b"),"wood":material("845d41"),
		"iron":material("514843"),"jar":material("bd7548"),"sand":material("ae9877",Stone,.52)}
	block(setpiece,"Explanada_recreada",Vector3(-.45,-.185,4.92),Vector3(17.7,1.15,9.3),shades.sand)
	chapel();tavern()
	var hero_group:=node(setpiece,"Tio_Santiago_posado_no_retrato",Vector3(-3.89,.40,4.85))
	hero=cast_member("santiago",hero_group.position,8,1.0)
	if not hero: quit(4); return
	pose_actor(hero,["Cabeza"],[Vector3(-5,26,-5)])
	pose_arm(hero,1,jug.to_global(Vector3(.178,.211,.035)))
	pose_arm(hero,-1,hero.to_global(Vector3(-.29,.92,.15)))
	var visitor:=cast_member("vecino",Vector3(-.36,.40,3.06),199,1.0)
	pose_actor(visitor,["Cabeza"],[Vector3(0,-17,0)])
	var visitor2:=cast_member("vecina",Vector3(.48,.405,2.36),-112,1.0)
	pose_actor(visitor2,["Cabeza"],[Vector3(1,22,-4)])
	var lighting:=WorldEnvironment.new();lighting.environment=Day.make_environment();vp.add_child(lighting)
	var sun:=DirectionalLight3D.new();sun.rotation_degrees=Day.SUN_ROTATION;sun.light_energy=Day.SUN_ENERGY;sun.shadow_enabled=not OS.get_cmdline_user_args().has("no-shadows");sun.directional_shadow_max_distance=38.0;vp.add_child(sun)
	cam=Camera3D.new();cam.near=.14;cam.far=950.;vp.add_child(cam);cam.make_current()
	var cameras: Array=[
		["miranda-epoca-camara-a",Vector3(-2.7,2.04,9.85),Vector3(-2.45,1.78,4.23),46.0],
		["miranda-epoca-camara-b",Vector3(-3.77,1.91,8.72),Vector3(-2.89,1.54,3.58),51.0],
		["miranda-epoca-camara-c",Vector3(-4.88,1.94,8.82),Vector3(-3.16,1.62,3.55),53.0]]
	var take:=OS.get_environment("TAKE")
	for shot:Array in cameras:
		if not take.is_empty() and not String(shot[0]).ends_with(take):continue
		cam.position=shot[1];cam.look_at(shot[2]);cam.fov=shot[3]
		vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		for settle in range(5):
			await process_frame
			await RenderingServer.frame_post_draw
		vp.render_target_update_mode=SubViewport.UPDATE_DISABLED
		var result_dir := OS.get_environment("CAPTURE_DIR")
		if result_dir.is_empty(): result_dir = "/downloads"
		DirAccess.make_dir_recursive_absolute(result_dir)
		var path := result_dir.path_join(String(shot[0]))+("-noshadow" if not sun.shadow_enabled else "")+".png"
		print("Saved ",path," status=",vp.get_texture().get_image().save_png(path)," mode=",RenderingServer.get_current_rendering_method())
	quit()
