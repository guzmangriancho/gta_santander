extends "res://scripts/filming/EP26MirandaFilm.gd"
## Present-day coda. Not presented as 1996. Main balcony uses the native landmark.
const CITY := Vector3(-716,0,-38)
var people:Array=[]
var close_one:Node3D
var blue:Material
var crowd_groups:Array=[]
var foreground:Array=[]
var balcony:Array=[]
var paper:MultiMeshInstance3D
var launch_body:Node3D
var flare:MeshInstance3D
var smoke:Array=[]
var confetti:Array=[]
var peñas:Array=[]
var lineas:Array=[]
var c_mat:StandardMaterial3D
const LAUNCH:=Vector3(-2.18,12.27,24.28)
const FLY_T:=.82
const POP_T:=1.51
const HEAD_COLORS:Array[Color]=[Color("efe5cc"),Color("2f5064"),Color("be423e"),Color("808b65"),Color("ca9e58"),Color("5a332c"),Color("6e6875"),Color("9aa7a8"),Color("bcb4a7"),Color("203844")]


func chunk_mesh(m:Mesh,p:Vector3,label:String) -> void:
	if m:mesh(setpiece,label,p-CITY,m,null)

func plaza_set() -> void:
	setpiece=node(vp,"Plaza_del_Ayuntamiento",Vector3.ZERO)
	var path:="assets/biblioteca/comun/texturas/suelos/"
	var soil:=material("ada59c",path+"tex_baldosa/tex_baldosa_albedo.png",.42)
	var paved:=material("b5b3ae",path+"tex_baldosa/tex_baldosa_albedo.png",.42)
	var asphalt:=material("5e5c58",path+"tex_asfalto/tex_asfalto_albedo.png",.42)
	var marking:=material("dddacf")
	var tris:=WorldDataLoader.build_grid_indices(101,101)
	var blocks:Array[Material]=[]
	for c:String in ["c0af9a","c3bab0","af7e65","908b81","b5a285","a9a094","cfbd9f","a39b8e","a7a3a0","8e8781","98745f","73787b"]:blocks.append(material(c))
	for c:Array in [["c_27_11",-942,190],["c_28_11",-442,190],["c_27_12",-942,-310],["c_28_12",-442,-310]]:
		var base:=str("data/processed/world/chunks/",c[0],"/");var center:=Vector3(c[1],0,c[2])
		chunk_mesh(WorldDataLoader.load_terrain_mesh(WorldDataLoader.resolve_repo_path(base+"terrain_mesh.bin"),tris,soil),center,"IGN_"+c[0])
		chunk_mesh(WorldDataLoader.load_pedestrian_mesh(WorldDataLoader.resolve_repo_path(base+"pedestrian_mesh.bin"),paved),center+Vector3(0,.035,0),"Peatonal_"+c[0])
		var roads:=WorldDataLoader.load_roads_meshes(WorldDataLoader.resolve_repo_path(base+"roads_mesh.bin"),asphalt,paved,marking)
		for road in roads.values():
			if road is Mesh:chunk_mesh(road,center,"Vial_"+c[0])
		var bmesh:=WorldDataLoader.load_buildings_mesh(WorldDataLoader.resolve_repo_path(base+"buildings_mesh.bin"),blocks)
		if bmesh:chunk_mesh(building_context(bmesh,center-CITY),center,"Catastro_perimetral_"+c[0])
	var doc:=GLTFDocument.new();var state:=GLTFState.new()
	if doc.append_from_file(WorldDataLoader.resolve_repo_path("assets/biblioteca/local/centro/ayuntamiento/modelos/ayuntamiento_fachada_v2.glb"),state)==OK:setpiece.add_child(doc.generate_scene(state))
	blue=material("2358a9")
	close_one=cast_fit("hoy2",Vector3(-.82,5.22,50.28),-42,1.02)
	for q:Array in [[-2.8,50.2],[1.1,50.5],[-3.7,49.0],[2.6,49.2],[-2.2,47.8],[.7,48.4],[3.55,48.3],[-4.9,47.5],[5.0,48.3],[-1.3,46.85],[1.45,47.25],[-4.45,50.25],[3.8,51.05],[-5.65,51.4],[5.65,51.5],[.54,52.2],[-2.84,52.6],[-.35,53.15],[2.52,53.25],[-6.35,49.23],[6.45,49.61],[-5.5,46.2],[-.18,45.5],[5.48,46.55]]:
		var i:=foreground.size();var id:="hoy"+str(i%6+1)
		var at:=Vector3(q[0],5.22,q[1]);var who:=cast_fit(id,at,165.+37.*sin(i*1.91),.91+.15*fposmod(i*.613,1.0))
		if who:
			if id!="hoy2":live_scarf(who, i%5!=4)
			var cloth:Node3D=null
			if i%4==0:
				cloth=node(setpiece,"Pañuelo_en_mano",Vector3.ZERO)
				var vertices:=PackedVector3Array([Vector3(0,-.025,0),Vector3(.35,-.17,.02),Vector3(.072,-.44,.046)])
				var ar:=[];ar.resize(Mesh.ARRAY_MAX);ar[Mesh.ARRAY_VERTEX]=vertices
				var geom:=ArrayMesh.new();geom.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,ar);var mat:=blue.duplicate() as StandardMaterial3D;mat.cull_mode=BaseMaterial3D.CULL_DISABLED
				mesh(cloth,"Tela",Vector3.ZERO,geom,mat)
			foreground.append([who,at,i,cloth])
	for j in range(5):
		var b:=cast_fit("hoy"+str((j+2)%6+1),Vector3(-6.40+1.48*j,10.993,24.23-.186*j),4.+13.*sin(j*1.4),.95+.03*j)
		if b:
			live_scarf(b,true);balcony.append(b)
	make_crowd()
	make_celebration()
	make_festival_decor()

func crowd_mesh(id:String, pose:int) -> ArrayMesh:
	var a:=cast_fit(id,Vector3.ZERO,0.)
	if pose==1:pose_arm(a,1,a.to_global(Vector3(.29,1.87,.11)))
	if pose==2:
		pose_arm(a,1,a.to_global(Vector3(.37,1.68,.12)));pose_arm(a,-1,a.to_global(Vector3(-.36,1.54,.12)))
	var vert:=PackedVector3Array();var norm:=PackedVector3Array();var color:=PackedColorArray();var inds:=PackedInt32Array()
	var root_x:=a.global_transform.affine_inverse();var tab:Dictionary={}
	for v in a.find_children("*","MeshInstance3D",true,false):
		var part:=v as MeshInstance3D;var label:=String(part.name).to_lower()
		if label.begins_with("pelo") and not ("raíz" in label or "raiz" in label or "núcleo" in label or "nucleo" in label or "base" in label or "masa" in label):continue
		if "índice" in label or "indice" in label or "meñique" in label or "menique" in label or "anular" in label or "medio" in label or "pulgar" in label or "ceja" in label or "ojo" in label or "nariz" in label or "costura" in label or "ribete" in label or "unión" in label:continue
		var trans:=root_x*part.global_transform
		for i in part.mesh.get_surface_count():
			var g:=part.mesh.surface_get_arrays(i);var m:=part.mesh.surface_get_material(i) as StandardMaterial3D
			var pts:PackedVector3Array=g[Mesh.ARRAY_VERTEX];var dirs:PackedVector3Array=g[Mesh.ARRAY_NORMAL];var faces:PackedInt32Array=g[Mesh.ARRAY_INDEX] if g[Mesh.ARRAY_INDEX] else PackedInt32Array(range(pts.size()))
			var paint:Color=m.albedo_color if m else Color(0.58,0.55,0.53)
			var orig_colors:PackedColorArray=g[Mesh.ARRAY_COLOR] if g[Mesh.ARRAY_COLOR] else PackedColorArray()
			var remap:=PackedInt32Array();remap.resize(pts.size())
			for j in pts.size():
				var tint0:=paint*orig_colors[j] if j<orig_colors.size() else paint
				var p:=trans*pts[j];var v0:=Vector3i(roundi(p.x*33.),roundi(p.y*38.),roundi(p.z*33.));var key:=[v0,tint0.to_rgba32()]
				if not tab.has(key):
					tab[key]=vert.size();vert.append(p);norm.append((trans.basis*dirs[j]).normalized() if dirs.size()>j else Vector3.UP);color.append(tint0)
				remap[j]=tab[key]
			for j in range(0,faces.size(),3):
				var v0:=remap[faces[j]];var v1:=remap[faces[j+1]];var v2:=remap[faces[j+2]]
				if v0!=v1 and v1!=v2 and v0!=v2:inds.append_array(PackedInt32Array([v0,v1,v2]))
	bind_poses.erase(a);bones.erase(a);a.free()
	if id!="hoy2" or pose>0:
		var shade0:=Color("11468f");var shade1:=Color("235caa")
		for face:Array in [[Vector3(-.193,1.50,-.106),Vector3(.177,1.50,-.108),Vector3(-.032,1.215,-.137)], [Vector3(-.16,1.49,.103),Vector3(.165,1.49,.104),Vector3(.012,1.268,.146)]]:
			var start:=vert.size();var d:Vector3=(face[1]-face[0]).cross(face[2]-face[0]).normalized()
			for k in range(3):
				vert.append(face[k]);norm.append(d);color.append(shade0 if k<2 else shade1)
			inds.append_array(PackedInt32Array([start,start+1,start+2,start+2,start+1,start]))
	var ar:=[];ar.resize(Mesh.ARRAY_MAX);ar[Mesh.ARRAY_VERTEX]=vert;ar[Mesh.ARRAY_NORMAL]=norm;ar[Mesh.ARRAY_COLOR]=color;ar[Mesh.ARRAY_INDEX]=inds
	var model:=ArrayMesh.new();model.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,ar)
	var mt:=StandardMaterial3D.new();mt.vertex_color_use_as_albedo=true;mt.roughness=.87;model.surface_set_material(0,mt)
	return model

func make_crowd() -> void:
	var rng:=RandomNumberGenerator.new();rng.seed=19840725
	var groups:=[]
	for i in range(12):groups.append([])
	var max_people:=int(OS.get_environment("FESTIVAL_CROWD"))
	if max_people<=0:max_people=1980
	for row in range(47):
		var z:=27.5+row*.78
		var half:=24.0-.070*row
		for col in range(63):
			var x:=(col-31)*.76+.39*float(row%2)+rng.randf_range(-.23,.23)+.19*sin(z*.7)
			if absf(x)>half or rng.randf()<.075:continue
			var too_close:=false
			if z>44.6 and z<54.6 and absf(x)<8.:
				for fg:Array in foreground:
					var p:Vector3=fg[1]
					if Vector2(x-p.x,z-p.z).length_squared()<.30:too_close=true;break
			if too_close or Vector2(x+.82,z-50.28).length_squared()<.52 or Vector2(x+2.53,z-52.47).length_squared()<1.07:continue
			var base:=lerpf(5.085,5.248,smoothstep(28.,62.,z))
			var i:=rng.randi_range(0,5);var j:=i+(6 if rng.randf()<.42 else 0)
			var color0:=rng.randi_range(0,9)
			if Vector2(x+9.1,z-34.5).length_squared()<32.:color0=2
			elif Vector2(x-8.9,z-38.0).length_squared()<38.:color0=3
			elif Vector2(x-5.6,z-48.3).length_squared()<26.:color0=4
			elif Vector2(x+5.1,z-46.4).length_squared()<25.:color0=1
			groups[j].append([Vector3(x,base,z+rng.randf_range(-.22,.22)),deg_to_rad(175.+rng.randf_range(-42.,42.)),rng.randf_range(.85,1.11),rng.randf_range(0.,TAU),color0])
	var allocated:=0
	for i in range(groups.size()):
		var rows:Array=groups[i];for k in range(rows.size()-1,0,-1):
			var pick:=rng.randi_range(0,k);var old:Array=rows[k];rows[k]=rows[pick];rows[pick]=old
		var n:=mini(rows.size(),ceili(float(max_people)/12.))
		rows.resize(n);allocated+=rows.size()
		var mm:=MultiMesh.new();mm.transform_format=MultiMesh.TRANSFORM_3D;mm.use_colors=true
		mm.mesh=crowd_mesh("hoy"+str(i%6+1),0 if i<6 else 1+i%2);mm.instance_count=n
		var inst:=MultiMeshInstance3D.new();inst.physics_interpolation_mode=Node.PHYSICS_INTERPOLATION_MODE_OFF;inst.name="Público_LOD_%02d"%i;inst.multimesh=mm
		inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		inst.custom_aabb=AABB(Vector3(-25,4,26),Vector3(51,5,47));setpiece.add_child(inst)
		for k in range(n):
			var rgb:=HEAD_COLORS[rows[k][4]]
			mm.set_instance_color(k,Color.WHITE.lerp(rgb,.48 if rows[k][4] in [1,2,3,4] else .19))
		crowd_groups.append([mm,rows])
	print("EP26 crowd incl. lead and balcony ",allocated+foreground.size()+balcony.size()+1)

func draw_crowd(t:float) -> void:
	for g:Array in crowd_groups:
		var mm:MultiMesh=g[0];var rows:Array=g[1]
		for i in rows.size():
			var r:Array=rows[i];var k:float=r[3];var ph:=k+t*(.85+.19*sin(k))
			var bob:=smoothstep(POP_T,POP_T+.24,t)*(1.-smoothstep(POP_T+.55,POP_T+1.3,t))*pow(maxf(0,sin((t-POP_T)*5.+k)),3.)*.12
			var root_basis:=Basis(Vector3.UP,float(r[1])+.096*sin(ph)) * Basis(Vector3.FORWARD,.024*sin(ph*1.51))
			var p:Vector3=r[0];p+=Vector3(.036*sin(ph),bob,.041*sin(ph*.62));mm.set_instance_transform(i,Transform3D(root_basis.scaled(Vector3.ONE*float(r[2])),p))

func make_celebration() -> void:
	launch_body=node(setpiece,"Cohete_ficticio_de_fiesta",LAUNCH)
	var gl:=StandardMaterial3D.new();gl.albedo_color=Color("f09941");gl.emission_enabled=true;gl.emission=Color("ffe493");gl.emission_energy_multiplier=4.
	var core:=StandardMaterial3D.new();core.albedo_color=Color("cf4a25")
	var body:=CylinderMesh.new();body.top_radius=.055;body.bottom_radius=.056;body.height=.27;body.radial_segments=10
	mesh(launch_body,"Cuerpo",Vector3.ZERO,body,core).cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var cap:=CylinderMesh.new();cap.top_radius=.012;cap.bottom_radius=.055;cap.height=.055;cap.radial_segments=9
	mesh(launch_body,"Punta",Vector3(0,.155,0),cap,core).cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var fire_ball:=SphereMesh.new();fire_ball.radius=.10;fire_ball.height=.20;fire_ball.radial_segments=9;fire_ball.rings=4
	mesh(launch_body,"Luz",Vector3(0,-.21,0),fire_ball,gl).cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	flare=mesh(setpiece,"Destello",Vector3.ZERO,fire_ball,gl);flare.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var puff:=SphereMesh.new();puff.radius=.4;puff.height=.8;puff.radial_segments=8;puff.rings=4
	for i in range(30):
		var mat:=StandardMaterial3D.new();mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA;mat.albedo_color=Color(.85,.87,.88,0.);mat.roughness=1.;mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
		var ms:=mesh(setpiece,"Estela_%02d"%i,Vector3.ZERO,puff,mat);ms.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF;smoke.append(ms)
	c_mat=StandardMaterial3D.new();c_mat.cull_mode=BaseMaterial3D.CULL_DISABLED;c_mat.vertex_color_use_as_albedo=true;c_mat.roughness=.77
	var quad:=QuadMesh.new();quad.size=Vector2(.070,.143);quad.material=c_mat
	var mm:=MultiMesh.new();mm.transform_format=MultiMesh.TRANSFORM_3D;mm.use_colors=true;mm.mesh=quad;mm.instance_count=1580
	paper=MultiMeshInstance3D.new();paper.physics_interpolation_mode=Node.PHYSICS_INTERPOLATION_MODE_OFF;paper.multimesh=mm;paper.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF;setpiece.add_child(paper)
	var rng:=RandomNumberGenerator.new();rng.seed=7251996
	for i in range(mm.instance_count):
		confetti.append(Vector4(rng.randf_range(-1,1),rng.randf_range(-1,1),rng.randf_range(-1,1),rng.randf_range(-1.,1.)))
		mm.set_instance_color(i,[Color("396db7"),Color("28447a"),Color("e3dfd0"),Color("bfcadc"),Color("ecc94f")][i%5])

func flight(t:float) -> Vector3:
	return LAUNCH + Vector3(2.1*t+3.4*t*t,8.1*t+18.9*t*t,1.7*t+.8*t*t)

func render_celebration(time:float) -> void:
	var ft:=time-FLY_T;var flash:=time-POP_T
	launch_body.visible=ft>=.0 and time<POP_T
	if launch_body.visible:
		launch_body.position=flight(ft)
		var d:=(flight(ft+.01)-flight(ft)).normalized();launch_body.quaternion=Quaternion(Vector3.UP,d)
	flare.visible=flash>=0. and flash<.142
	if flare.visible:
		flare.position=flight(POP_T-FLY_T); flare.scale=Vector3.ONE*(1.8+clampf(1.-flash*7.,0.,1.)*7.2)
	for i in smoke.size():
		var ms:MeshInstance3D=smoke[i];var emit:=float(i)*.023;var age:=ft-emit
		ms.visible=age>=0 and age<2.9
		if ms.visible:
			ms.position=flight(minf(emit,POP_T-FLY_T))+Vector3(age*.85+.11*sin(i*5.62)*age,age*.27,.20*cos(i*2.33)*age)
			ms.scale=Vector3.ONE*(.12+age*.53+.07*float(i%3));ms.scale.y*=.78+.3*cos(i*7.7)
			var mat:=ms.material_override as StandardMaterial3D;mat.albedo_color=Color(.84,.85,.84,(1.-smoothstep(1.05,2.9,age))*(.26-.02*float(i%3)))
	paper.visible=flash>.11 and flash<13.5
	if paper.visible:
		var since:=flash-.11
		for i in confetti.size():
			var q:Vector4=confetti[i];var k:=q.w*7.31
			var wave:=float(i%3);var dt:=since-.44*wave
			var sy:=10.9 if wave==0. else 7.1
			var start:=Vector3(-2.3+wave*6.2,sy,25.+wave*5.1)
			var p:=start+Vector3(q.x*1.91+dt*(.4+q.x*4.9),q.y*.8+dt*(q.z*2.4+2.7)-.54*dt*dt,q.z*2.5+dt*(3.7+q.z*3.1))
			p.x+=.26*sin(dt*5.2+q.y*7.);p.y+=.13*sin(dt*4.+q.x*9.);var b:=Basis.from_euler(Vector3(k+3.3*dt,k*.3+2.*dt,k*.76+dt*5.4))
			paper.multimesh.set_instance_transform(i,Transform3D(b,p if p.y>4.9 and dt>0. else Vector3(0,-100,0)))

func run() -> void:
	setup_view();resolve_take("plaza_general",11.0);plaza_set();equipment();cam.far=145
	await render_takes()

func pose_take(t:float) -> void:
	var u:=clampf(t/maxf(shot_len,.01),0.,1.)
	var x:=t
	match action:
		"plaza_chupinazo":x=t
		"plaza_panuelo":x=t+3.26
		"plaza_general":x=t+6.57
		"plaza_tumulto":x=t+2.63
		"plaza_balcon":x=t+12.97
		"plaza_fin":x=t+20.37
		_:x=24.
	draw_crowd(x);render_celebration(x);dress_motion(x)
	for k in foreground.size():
		var a:Node3D=foreground[k][0];var at:Vector3=foreground[k][1];var cloth:Node3D=foreground[k][3]
		var ph:=float(k)*1.63+x*(.89+.16*sin(k*.95));var prep:=smoothstep(.59,1.42,x);var cheer:=.49+.46*sin(ph)
		a.position=at+Vector3(.033*sin(ph),.095*prep*pow(maxf(sin(ph*1.8),0.),7.),.04*sin(ph*.83))
		watch(a,ph,10.*sin(ph*.32),-3.-7.*cheer*prep)
		if k%3!=1:
			pose_arm(a,1,a.to_global(Vector3(.32+.08*sin(ph),.84+(.29+.69*cheer)*prep,.13+.27*cheer*prep)))
		if cloth:
			var wrist:Node3D=bones[a].get("Mano1")
			cloth.global_position=wrist.global_position+Vector3(0,.008,.022) if wrist else a.global_position+Vector3(.24,1.30,0)
			cloth.rotation=Vector3(.5*sin(ph*2.),a.rotation.y+1.08*sin(ph),.4*sin(ph*1.34))
	watch(close_one,x,9.+8.*sin(.89*x),-3.)
	if action=="plaza_panuelo":pose_arm(close_one,-1,close_one.to_global(Vector3(-.27,.89+.49*pow(absf(sin(x*2.91)),3.),.14)))
	for i in balcony.size():
		var a:Node3D=balcony[i];var ph:=i*.39+x;watch(a,ph,15.*sin(ph),-4.2)
		if i==3 and x<1.30:pose_arm(a,1,LAUNCH+Vector3(0,-.18,0))
		elif i%2==0:pose_arm(a,1,a.to_global(Vector3(.34,.77+.79*pow(absf(sin(ph*1.24)),3.),.3)))
	var p:Vector3;var eye:Vector3
	match action:
		"plaza_chupinazo":
			var tilt:=smoothstep(.59,1.52,t);var drop:=smoothstep(1.70,3.22,t)
			p=Vector3(6.3-1.96*u,9.08+.60*u,42.5-1.8*u);eye=Vector3(-1.25+3.25*tilt,12.25+8.5*tilt-6.5*drop,22.5+1.10*tilt);cam.fov=48
		"plaza_panuelo":
			p=Vector3(-2.27-.22*u,7.02+.16*u,52.64+.18*u);eye=Vector3(-.64+.10*u,6.43+.08*u,49.58-.22*u);cam.fov=57
		"plaza_tumulto":
			p=Vector3(.9+1.30*u,14.65+.58*u,24.85+.90*u);eye=Vector3(-1.5+3.22*u,5.22+.16*u,39.4+1.17*u);cam.fov=58
		"plaza_balcon":
			p=Vector3(8.76-1.7*u,8.88+.72*u,38.65+.80*u);eye=Vector3(-2.36,10.91+1.01*u,22.02);cam.fov=49
		"plaza_fin":
			p=Vector3(.26-.62*u,10.15+2.47*u,58.1+2.90*u);eye=Vector3(-2.65,13.95+.71*u,22.1);cam.fov=65
		"fachada_completa":
			p=Vector3(1.75,11.15,66.2);eye=Vector3(-2.55,14.4,22.10);cam.fov=72
		_:
			p=Vector3(-8.41+4.31*u,12.45-2.11*u,50.15+3.91*u);eye=Vector3(-3.65+1.65*u,10.24+1.02*u,22.84);cam.fov=65
	cam.position=p;cam.look_at(eye)

func textile(hex:String) -> StandardMaterial3D:
	var m:=material(hex);m.cull_mode=BaseMaterial3D.CULL_DISABLED;m.roughness=.91;return m

func triangle(m:Material, parent:Node3D, pts:PackedVector3Array) -> void:
	var ar:=[];ar.resize(Mesh.ARRAY_MAX);ar[Mesh.ARRAY_VERTEX]=pts
	var ge:=ArrayMesh.new();ge.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,ar)
	var inst:=mesh(parent,"Tela_fiesta",Vector3.ZERO,ge,m);inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func live_scarf(a:Node3D, add_front:bool) -> void:
	var mt:=textile("2464b8");var place:=a.find_child("Torso",true,false) as Node3D
	if not place:return
	var at:=node(a,"Pañueluco_Santander",Vector3.ZERO)
	triangle(mt,at,PackedVector3Array([Vector3(-.177,1.535,-.108),Vector3(.173,1.535,-.108),Vector3(-.015,1.22,-.164)]))
	if add_front:
		triangle(mt,at,PackedVector3Array([Vector3(.165,1.52,.107),Vector3(-.159,1.52,.107),Vector3(.014,1.285,.160)]))

func flag_strip(f:Array, track:float) -> void:
	var a:ImmediateMesh=f[0];var colors:Array=f[1];var w:float=f[2];var h:float=f[3];var q:float=f[4];a.clear_surfaces()
	for i in range(colors.size()):
		a.surface_begin(Mesh.PRIMITIVE_TRIANGLES,colors[i]);var yo:=h/float(colors.size());var top:=h*.5-i*yo
		for j in range(10):
			var t0:=float(j)/10.;var t1:=float(j+1)/10.;var aa:=Vector3(w*t0,top-t0*.09,.20*sin(track*3.+q+t0*7.)*t0);var bb:=Vector3(w*t1,top-t1*.09,.20*sin(track*3.+q+t1*7.)*t1)
			for pos:Vector3 in [aa,aa-Vector3(0,yo,0),bb,bb,aa-Vector3(0,yo,0),bb-Vector3(0,yo,0)]:a.surface_add_vertex(pos)
		a.surface_end()

func make_festival_decor() -> void:
	var white:=textile("e9eef3");var azure:=textile("2669bc");var cyan:=textile("73b4de");var red:=textile("ad3248");var green:=textile("2b754c");var lime:=textile("d9be57");var violet:=textile("665587");var ink:=material("4b4a43");var lead:=material("d5cebb")
	var rng:=RandomNumberGenerator.new();rng.seed=7262026
	for r in range(7):
		var z:=30.8+r*4.86;var half:=20.3-.40*r
		var y:=9.5+(r%3)*.24
		for i in range(35):
			var x:=(float(i)/34.*2.-1.)*half;var a0:=x/half
			var py:=y-(1.-a0*a0)*.96+.035*float(r%2)
			var p:=Vector3(x,py,z+.5*a0)
			if i<34:
				var a1:=(float(i+1)/34.*2.-1.);var pp:=Vector3(a1*half,y-(1.-a1*a1)*.96+.035*float(r%2),z+.5*a1)
				var m:=CylinderMesh.new();m.height=p.distance_to(pp);m.top_radius=.013;m.bottom_radius=.013;m.radial_segments=5
				var link:=mesh(setpiece,"Cuerda",(p+pp)/2.,m,ink);link.quaternion=Quaternion(Vector3.UP,(pp-p).normalized());link.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var hanger:=node(setpiece,"Banderola",p+Vector3(.01,-.024,0));var mat:=azure if (i+r)%2 else white
			triangle(mat,hanger,PackedVector3Array([Vector3(-.21,0,0),Vector3(.23,-.012,0),Vector3(.08,-.49,.037)]));lineas.append([hanger,rng.randf_range(0.,TAU)])
		for sign0 in [-1,1]:
			var H:=y-5.14
			block(setpiece,"Mástil_tendido",Vector3(sign0*half,5.14+H*.5,z+sign0*.5),Vector3(.11,H,.11),ink)
	var sets:=[ [red,white,red],[green,white],[azure,white,azure],[lime,red],[violet,white,violet],[cyan,azure],[white,azure],[red,lime,red] ]
	var anchors:=[Vector2(-9.2,34.7),Vector2(9.6,36.85),Vector2(-2.8,38.42),Vector2(13.3,42.6),Vector2(-13.45,42.25),Vector2(7.65,48.05),Vector2(-6.46,47.38),Vector2(.45,44.75),Vector2(15.6,50.62),Vector2(-13.93,52.15),Vector2(-3.8,54.2),Vector2(4.28,33.2),Vector2(-13.1,30.5),Vector2(17.1,46.1),Vector2(-18.,47.1),Vector2(12.7,52.75),Vector2(-9.55,57.26),Vector2(8.65,58.1)]
	for i in anchors.size():
		var p2:Vector2=anchors[i];var root:=node(setpiece,"Bandera_de_agrupación",Vector3(p2.x,5.22,p2.y));var H:=rng.randf_range(2.2,3.37)
		var staff:=CylinderMesh.new();staff.radial_segments=8;staff.height=H;staff.top_radius=.022;staff.bottom_radius=.022
		mesh(root,"Asta",Vector3(0,H*.5,0),staff,lead)
		var wind:=ImmediateMesh.new();var inst:=mesh(root,"Paño en movimiento",Vector3(0,H-.36,0),wind,null);inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var entry:Array=[wind,sets[i%sets.size()],rng.randf_range(1.05,1.85),rng.randf_range(.62,.96),rng.randf_range(0.,TAU),root]
		peñas.append(entry);flag_strip(entry,0.)
	# Two dense foliage masses and white tents at the back echo the municipal wide views.
	for q:Array in [[18.25,55.98],[-18.75,51.62],[20.1,42.5]]:
		var p2:=Vector3(q[0],5.21,q[1]);var bark:=material("594b37");var trunk:=CylinderMesh.new();trunk.top_radius=.15;trunk.bottom_radius=.32;trunk.height=4.4;trunk.radial_segments=9
		mesh(setpiece,"Tronco",p2+Vector3(0,2.2,0),trunk,bark)
		for j in range(17):
			var dr:=rng.randf_range(0.,TAU);var radius:=rng.randf_range(.08,3.10);var a0:=Vector3(cos(dr)*radius,rng.randf_range(3.8,6.95)-radius*.26,sin(dr)*radius)
			var g:=SphereMesh.new();g.radius=rng.randf_range(.75,1.75);g.height=g.radius*rng.randf_range(1.25,2.05);g.rings=5;g.radial_segments=9
			mesh(setpiece,"Follaje_de_plaza",p2+a0,g,material(["364833","485738","596241","454d32","425935"][j%5]))
	for q:Array in [[-14.,64.],[9.,65.1],[-7.,65.1]]:
		var at:=Vector3(q[0],5.15,q[1]);var roof:=CylinderMesh.new();roof.bottom_radius=3.24;roof.top_radius=.10;roof.height=1.55;roof.radial_segments=4
		var mi:=mesh(setpiece,"Carpa_perimetral",at+Vector3(0,3.36,0),roof,white);mi.rotation.y=PI/4
		for i in [-1,1]:
			for j in [-1,1]:block(setpiece,"Soporte_carpa",at+Vector3(i*2.22,1.27,j*2.22),Vector3(.08,2.55,.08),lead)

func dress_motion(x:float) -> void:
	for p:Array in lineas:
		var n:Node3D=p[0];var q:float=p[1];n.rotation.x=.13*sin(x*2.6+q)+.04*cos(x*4.2+q);n.rotation.z=.085*sin(x*1.8+q)
	for f:Array in peñas:
		var n:Node3D=f[5];var q:float=f[4];n.rotation.y=.45+.55*sin(x*1.77+q);n.rotation.z=.069*sin(x*2.3+q);flag_strip(f,x)

func building_context(src:ArrayMesh,center:Vector3) -> ArrayMesh:
	var result:=ArrayMesh.new()
	for j in src.get_surface_count():
		var ar:=src.surface_get_arrays(j);var pts:PackedVector3Array=ar[Mesh.ARRAY_VERTEX];var ix=ar[Mesh.ARRAY_INDEX]
		var out:=PackedInt32Array();var coords:=PackedVector3Array();var norms:=PackedVector3Array();var srcn:PackedVector3Array=ar[Mesh.ARRAY_NORMAL];var ids:Dictionary={}
		for i in range(0,ix.size() if ix else pts.size(),3):
			var a:int=ix[i] if ix else i;var b:int=ix[i+1] if ix else i+1;var c:int=ix[i+2] if ix else i+2
			var p:Vector3=(pts[a]+pts[b]+pts[c])/3.+center
			if p.z<55. or p.z>275. or absf(p.x)>172.:continue
			for k in [a,b,c]:
				if not ids.has(k):ids[k]=coords.size();coords.append(pts[k]);norms.append(srcn[k])
				out.append(ids[k])
		if out.is_empty():continue
		var v:=[];v.resize(Mesh.ARRAY_MAX);v[Mesh.ARRAY_VERTEX]=coords;v[Mesh.ARRAY_NORMAL]=norms;v[Mesh.ARRAY_INDEX]=out
		result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,v);result.surface_set_material(result.get_surface_count()-1,src.surface_get_material(j))
	return result
