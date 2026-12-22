extends "res://scripts/filming/_PeriodWithoutWristLog.gd"
## EP26 Miranda. Ground and light stay fixed; independent camera, cast and prop tracks.
var fps:=10.0
var frame_width:=432
var shot_len:=10.0
var out:=""
var action:="portal"
var cast_scenes:Dictionary={}
var motions:Dictionary={}
var bones:Dictionary={}
var walkers:Array=[]
var bind_poses:Dictionary={}
var jul_base:Vector3
var rest:Dictionary={}

func setup_view() -> void:
	out=OS.get_environment("CAPTURE_DIR")
	if out.is_empty():out="/tmp/ep26-film"
	if not OS.get_environment("FPS").is_empty():fps=float(OS.get_environment("FPS"))
	if not OS.get_environment("WIDTH").is_empty():frame_width=int(OS.get_environment("WIDTH"))
	action=OS.get_environment("TAKE")
	vp=SubViewport.new();vp.size=Vector2i(frame_width,roundi(frame_width*16.0/9));vp.render_target_update_mode=SubViewport.UPDATE_DISABLED;vp.own_world_3d=true;root.add_child(vp)

func equipment() -> void:
	var lighting:=WorldEnvironment.new();lighting.environment=Day.make_environment();vp.add_child(lighting)
	var sun:=DirectionalLight3D.new();sun.rotation_degrees=Day.SUN_ROTATION;sun.light_energy=Day.SUN_ENERGY;sun.shadow_enabled=true;sun.directional_shadow_max_distance=48.0;vp.add_child(sun)
	cam=Camera3D.new();cam.near=.14;cam.far=290;vp.add_child(cam);cam.make_current()

func cast_fit(file:String,p:Vector3,yaw:float,scale_by:float=1.) -> Node3D:
	if not cast_scenes.has(file):
		var doc:=GLTFDocument.new();var data:=GLTFState.new()
		if doc.append_from_file(ProjectSettings.globalize_path("res://episode26/cast/"+file+".glb"),data)!=OK: return null
		cast_scenes[file]=doc.generate_scene(data) as Node3D
		motions[file]=WorldDataLoader.load_json(ProjectSettings.globalize_path("res://episode26/cast/"+file+"-walk.json"))
	var instance:=cast_scenes[file].duplicate() as Node3D
	setpiece.add_child(instance);instance.position=p;instance.rotation_degrees.y=yaw;instance.scale=Vector3.ONE*scale_by
	var source:Dictionary=motions[file].frames[0]
	var targets:Dictionary={}
	for key in source:
		var part:=instance.find_child(key,true,false) as Node3D
		if part:targets[key]=part
	bones[instance]=targets
	var binds:Dictionary={}
	for key in targets:binds[key]=targets[key].transform
	bind_poses[instance]=binds
	return instance

func pose_arm(actor:Node3D, side:int, target:Vector3) -> void:
	if bind_poses.has(actor):
		for stem:String in ["Hombro","Codo","Mano"]:
			var key:=stem+str(side)
			var part:Node3D=bones[actor].get(key)
			if part:part.transform=bind_poses[actor][key]
	super.pose_arm(actor,side,target)

func walk(a:Node3D,file:String,time:float) -> void:
	var m:Dictionary=motions[file];var fs:Array=m.frames;var frame:=fposmod(time,float(m.period))*fs.size()/float(m.period)
	var lower:=floori(frame);var upper:=(lower+1)%fs.size();var fraction:=frame-lower
	var targets:Dictionary=bones[a];var f:Dictionary=fs[lower];var g:Dictionary=fs[upper]
	for k in targets:
		var v:Array=f[k];var w:Array=g[k];var b:Node3D=targets[k]
		b.position=Vector3(v[0],v[1],v[2]).lerp(Vector3(w[0],w[1],w[2]),fraction)
		b.quaternion=Quaternion(v[3],v[4],v[5],v[6]).normalized().slerp(Quaternion(w[3],w[4],w[5],w[6]).normalized(),fraction)

func add_walk(id:String,origin:Vector3,yaw:float,scale_by:float,phase:float,rate:float=1.) -> void:
	var a:=cast_fit(id,origin,yaw,scale_by)
	if a:walkers.append([a,id,origin,Vector3(sin(deg_to_rad(yaw)),0,cos(deg_to_rad(yaw))),phase,rate])

func move_walkers(t:float) -> void:
	for w:Array in walkers:
		var a:Node3D=w[0];var speed:=float(motions[w[1]].speed)*float(w[5])*a.scale.x
		a.position=w[2]+w[3]*(speed*t)
		walk(a,w[1],t*float(w[5])+float(w[4]))

func watch(a:Node3D,t:float,yaw:float,pitch:float=0.) -> void:
	var b:Node3D=bones[a].get("Cabeza")
	if b:b.rotation_degrees=Vector3(pitch+1.7*sin(t*1.27),yaw+3.6*sin(t*.93),1.6*sin(t*.71))

func resolve_take(default_take:String, seconds:float) -> void:
	if action.is_empty():action=default_take
	shot_len=seconds
	if not OS.get_environment("SECONDS_PER_TAKE").is_empty():shot_len=float(OS.get_environment("SECONDS_PER_TAKE"))

func render_takes() -> void:
	var list:=OS.get_environment("TAKES")
	if not list.is_empty():
		for n in list.split(","):
			var p:=n.split(":");action=p[0]
			if p.size()>1:shot_len=float(p[1])
			await render_take()
	else:await render_take()
	for instance:Node3D in cast_scenes.values():instance.free()
	cast_scenes.clear();quit()

func render_take() -> void:
	var path:=out.path_join(action);DirAccess.make_dir_recursive_absolute(path)
	var stride:=maxi(1,int(OS.get_environment("STEP")))
	var frame_count:=maxi(1,ceili(shot_len*fps))
	var bounds:=OS.get_environment("FRAME_RANGE").split(":")
	var start:=int(bounds[0]);var stop:=mini(frame_count,int(bounds[1])) if bounds.size()>1 else frame_count
	vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	var warmed:=false
	for i in range(start,stop,stride):
		var name:=path.path_join("%05d.jpg"%i)
		if FileAccess.file_exists(name):continue
		var t:=float(i)/fps
		pose_take(t)
		if not warmed:
			for j in range(4):
				await process_frame
				await RenderingServer.frame_post_draw
			warmed=true
		await process_frame
		await RenderingServer.frame_post_draw
		var img:=vp.get_texture().get_image()
		if img.save_jpg(name,.88)!=OK: quit(4);return
		if i%20==0:print(action," ",i,"/",frame_count)
	print("EP26 TAKE ",action," ",frame_count," frames at ",fps," fps ",vp.size," ",RenderingServer.get_current_rendering_method())

func miranda_set() -> void:
	setpiece=node(vp,"Miranda_IGN",-Anchor)
	var period:=node(setpiece,"Miranda_recreacion",Anchor)
	var ground:=WorldDataLoader.load_terrain_mesh(WorldDataLoader.resolve_repo_path("data/processed/world/chunks/c_31_13/terrain_mesh.bin"),WorldDataLoader.build_grid_indices(101,101))
	mesh(setpiece,"Terreno_IGN_c_31_13",Vector3(1058,0,-810),ground,material("a9a184",Turf,.33));setpiece=period
	shades={"wall":material("c1a786",Stone,1.05),"trim":material("bb9973",Stone,1.1),"stone":material("ac9579",Stone,1.3),"tile":material("ae704d",Terra,1.1),"dark":material("49413b"),"wood":material("845d41"),"iron":material("514843"),"jar":material("bd7548"),"sand":material("ae9877",Stone,.52)}
	block(setpiece,"Explanada_recreada",Vector3(-.45,-.185,4.92),Vector3(17.7,1.15,9.3),shades.sand)
	chapel();tavern()
	var inner:=jug.get_parent() as Node3D
	block(inner,"Interior_hombro_de_puerta",Vector3(-.37,1.40,-1.45),Vector3(3.07,3.0,.15),shades.dark)
	block(inner,"Interior_panel_lateral",Vector3(.91,1.34,-.65),Vector3(.12,2.70,1.49),shades.dark)
	hero=cast_fit("santiago",Vector3(-3.89,.40,4.85),8)
	jul_base=jug.position
	for key in bones[hero]:
		var b:Node3D=bones[hero][key];rest[key]=b.transform
	add_walk("vecino",Vector3(-6.2,.405,7.85),90,.98,.10,.88)
	add_walk("vecina2",Vector3(5.9,.408,7.16),-90,1.0,.68,.87)
	add_walk("feriante",Vector3(5.6,.42,4.02),-90,.99,.24,.89)
	add_walk("vecina",Vector3(-4.9,.42,6.25),90,.98,1.12,.91)
	var origin:=Vector3(1.5,.405,2.50)
	for i in range(4):
		var name_text:String=["vecino","vecina","feriante","vecina2"][i];var a:=cast_fit(name_text,origin+Vector3(1.08*cos(i*1.57),0,.85*sin(i*1.57)),i*90+190,.95+.02*i);a.set_meta("danza",i);a.set_meta("local",a.position);a.set_meta("yaw",a.rotation_degrees.y)

func run() -> void:
	setup_view();resolve_take("miranda_portal",10.0);miranda_set();equipment();await render_takes()

func pose_take(t:float) -> void:
	var u:=clampf(t/maxf(shot_len,.01),0,1)
	var cue:=0.0
	if action=="miranda_gesto":cue=2.2
	elif action=="miranda_baile":cue=4.35
	elif action=="miranda_detalle":cue=5.5
	move_walkers(t+cue)
	for c in setpiece.get_children():
		if c.has_meta("danza"):
			var a:=c as Node3D;var i:=int(a.get_meta("danza"));var pose:Vector3=a.get_meta("local");var phase:=(t+cue)*2.85+float(i)*1.65
			a.position=pose+Vector3(.12*sin(phase),0,.045*cos(phase))
			a.rotation_degrees.y=float(a.get_meta("yaw"))+10.*sin(phase*.68)
			var id:String=["vecino","vecina","feriante","vecina2"][i]
			a.position=pose
			watch(a,t+float(i)*.83,5.*sin(phase*.45),2.)
			var bt:Node3D=bones[a].get("Torso")
			if bt:bt.rotation_degrees=Vector3(1.7*sin(phase),.9*cos(phase),2.2*sin(phase*.93))
			var pulse:=smoothstep(.09,.38,sin(phase*.54))
			pose_arm(a,1,a.to_global(Vector3(.31,.90+.22*pulse,.17+.18*pulse)))
			pose_arm(a,-1,a.to_global(Vector3(-.30,.91+.11*pulse,.12)))
	for k in rest:
		var b:Node3D=bones[hero][k];b.transform=rest[k]
	var epoch:=t+cue
	watch(hero,epoch,15.+13.*smoothstep(1.,4.0,epoch),-4.9+3.1*cos(epoch*.57))
	jug.position=jul_base+Vector3(-.035*smoothstep(3.1,4.65,epoch),.039*sin(PI*smoothstep(3.1,4.65,epoch)),.026*smoothstep(3.1,4.6,epoch))
	jug.rotation_degrees.y=8.*smoothstep(3.25,4.6,epoch)
	pose_arm(hero,1,jug.to_global(Vector3(.152,.211,.026)))
	pose_arm(hero,-1,hero.to_global(Vector3(-.289,.92,.15+.026*sin(epoch*1.1))))
	var p:Vector3;var aim:Vector3
	match action:
		"miranda_gesto":
			p=Vector3(-4.88+.39*u,1.88+.06*u,8.82-.78*u);aim=Vector3(-3.11-.44*u,1.61-.10*u,3.68+.57*u);cam.fov=52
		"miranda_baile":
			p=Vector3(4.82-1.07*u,2.18-.20*u,7.95-.49*u);aim=Vector3(1.43,1.38+.22*u,2.63);cam.fov=54
		"miranda_detalle":
			p=Vector3(-4.61+.68*u,1.52+.12*u,7.09-.43*u);aim=Vector3(-3.68-.23*u,1.42+.06*u,4.88);cam.fov=45
		_:
			p=Vector3(-.13-1.42*u,3.08-.52*u,12.60-2.80*u);aim=Vector3(-.56-.38*u,2.15-.17*u,2.11+.45*u);cam.fov=56
	cam.position=p;cam.look_at(aim)
