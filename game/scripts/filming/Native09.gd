extends SceneTree
const DAY=preload("res://scripts/world/SantanderDaylight.gd")
const O=Vector3(2650,0,-238)
const ARC=Vector3(2653.55,0,-239.9)
const ACROSS=Vector3(.729,0,.684)
var vp:SubViewport
var stage:Node3D
var wm:WorldManager
var cam:Camera3D
var sun:DirectionalLight3D
var env:Environment
var sea:ShaderMaterial
var props:Node3D
var hull:Node3D
var arch:Node3D
var modern:Node3D
var base:Node3D
var plug:Node3D
var river:Node3D
var waves:Node3D
var spray:MultiMeshInstance3D
var shards:MultiMeshInstance3D
var gull:Node3D
var birds:Array[Node3D]=[]
var buildings:Array[Node3D]=[]
var outdir:String
var lib:String
var rng:=RandomNumberGenerator.new()
var water_foam:ShaderMaterial
var tests:bool=false
var near_mode:String
var n_width:int
var crest_mat:ShaderMaterial
var crest_mesh:MeshInstance3D
var plume:MultiMeshInstance3D
var people:Array[Node3D]=[]
var players:Array[AnimationPlayer]=[]
var sea_dir:=Vector3(.64,0.,-.768)

var frames_saved:=0
func _initialize()->void:
	call_deferred("run")
func v(x:Array)->Vector3:
	return Vector3(float(x[0]),float(x[1]),float(x[2]))
func rgb(c:String)->Color:
	return Color.from_string(c,Color.WHITE)
func mat(c:String,r:float=.89)->StandardMaterial3D:
	var m:=StandardMaterial3D.new()
	m.albedo_color=rgb(c)
	m.roughness=r
	return m
func add(m:Mesh,p:Vector3,s:Vector3,c:Material,parent:Node3D)->MeshInstance3D:
	var n:=MeshInstance3D.new()
	n.mesh=m
	n.position=p
	n.scale=s
	if c: n.material_override=c
	parent.add_child(n)
	return n
func box(p:Vector3,s:Vector3,c:Material,parent:Node3D)->MeshInstance3D:
	return add(BoxMesh.new(),p,s,c,parent)
func load_glb(path:String,parent:Node3D,at:Vector3)->Node3D:
	var d:=GLTFDocument.new()
	var s:=GLTFState.new()
	var err:=d.append_from_file(path,s)
	if err!=OK:
		push_error("GLB import "+path+": "+str(err))
		return Node3D.new()
	var n:=d.generate_scene(s) as Node3D
	parent.add_child(n)
	n.position=at
	return n
func stone_geo(nm:String)->Material:
	var sm:=ShaderMaterial.new()
	var sh:=Shader.new()
	sh.code="""shader_type spatial;
render_mode diffuse_burley, cull_disabled;
varying vec3 pos;
uniform vec4 stone : source_color;
float hash(vec3 p){p=fract(p*.3183099+vec3(.17,.193,.137));p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float noise(vec3 p){ vec3 i=floor(p), u=fract(p);u=u*u*(3.-2.*u);
return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),u.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),u.x),u.y),mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),u.x),mix(hash(i+vec3(0,1,1)),hash(i+1.),u.x),u.y),u.z);}
void vertex(){pos=VERTEX;}
void fragment(){float k=noise(pos*4.8)+noise(pos*24.)*.25+noise(pos*81.)*.14;
float lines=sin(pos.y*30.+pos.z*1.8+noise(pos*3.)*2.7);
ALBEDO=stone.rgb*(.70+k*.52+lines*.06);ROUGHNESS=.92;METALLIC=0.;}
"""
	sm.shader=sh
	sm.set_shader_parameter("stone",rgb(nm))
	return sm
func make_hull(p:Node3D)->Node3D:
	var g:=Node3D.new();p.add_child(g)
	var sheets=[[-1.86,.22,.46],[-1.45,.65,.28],[-.85,.83,.19],[-.12,.87,.16],[.57,.80,.20],[1.22,.60,.32],[1.73,.28,.51],[1.97,.045,.79]]
	var rings:Array=[]
	for a in sheets:
		var z:float=a[0];var w:float=a[1];var y:float=a[2]
		rings.append([Vector3(-w,y,z),Vector3(-w*.92,y-.17,z),Vector3(-w*.74,-.12,z*.93),Vector3(-w*.43,-.35,z*.90),Vector3(w*.43,-.35,z*.90),Vector3(w*.74,-.12,z*.93),Vector3(w*.92,y-.17,z),Vector3(w,y,z),Vector3(w*.65,y-.035,z*.95),Vector3(w*.48,.14,z*.79),Vector3(-w*.48,.14,z*.79),Vector3(-w*.65,y-.035,z*.95)])
	var st:=SurfaceTool.new();st.begin(Mesh.PRIMITIVE_TRIANGLES);st.set_smooth_group(-1)
	for k in range(rings.size()-1):
		for i in range(12):
			var j:=(i+1)%12
			for q in [rings[k][i],rings[k+1][i],rings[k][j],rings[k][j],rings[k+1][i],rings[k+1][j]]:st.add_vertex(q)
	for k:int in [0,7]:
		for i in range(12):
			var j:=(i+1)%12
			var center:=Vector3(0.,0.,float(sheets[k][0])*.94)
			for q in ([center,rings[k][i],rings[k][j]] if k==0 else [center,rings[k][j],rings[k][i]]): st.add_vertex(q)
	st.generate_normals()
	var cave:=stone_geo("8b8374")
	add(st.commit(),Vector3.ZERO,Vector3.ONE,cave,g)
	var lin:=stone_geo("9f8d6d");var seam:=mat("80653a");var fibers:=mat("ccb38d")
	var s:=SphereMesh.new();s.radial_segments=24;s.rings=12
	for j:int in [0,1]:
		var p0:=Vector3(-.21+.41*j,.345,-.37+.57*j)
		var b:=add(s,p0,Vector3(.53,.38,.66),lin,g)
		b.rotation=Vector3(.19,-.25+.48*j,.17-.25*j)
		for q in range(3):
			var tie:=TorusMesh.new();tie.inner_radius=.240+q*.004;tie.outer_radius=.257+q*.004;tie.rings=15;tie.ring_segments=7
			var o:=add(tie,p0+Vector3(.015*(q-1),-.015+(q-1)*.017,.012),Vector3(1.,.61,1.17),seam,g)
			o.rotation=Vector3(1.07,-.16,.22-.24*j)
		for q in range(4):
			var small:=add(s,p0+Vector3(-.043+q*.030,.172+(q%2)*.028,-.035),Vector3(.102,.102,.159),fibers,g)
			small.rotate_y(q*.52)
	return g
func scatter(p:Node3D,n:int,m:Mesh,c:Material)->MultiMeshInstance3D:
	var node:=MultiMeshInstance3D.new()
	var mm:=MultiMesh.new();mm.transform_format=MultiMesh.TRANSFORM_3D;mm.use_colors=true;mm.mesh=m;mm.instance_count=n
	node.multimesh=mm;node.physics_interpolation_mode=Node.PHYSICS_INTERPOLATION_MODE_OFF;node.material_override=c;node.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.custom_aabb=AABB(Vector3(-8000,-20,-8000),Vector3(16000,1000,16000))
	p.add_child(node)
	return node
func willow_bank(p:Node3D)->Node3D:
	var gr:=Node3D.new();p.add_child(gr)
	gr.position=Vector3(3150,0,-2200)
	var colors:Array[Material]=[stone_geo("596043"),stone_geo("776549"),stone_geo("696950"),stone_geo("8e7c5b")]
	var sn:=SphereMesh.new();sn.radial_segments=12;sn.rings=7
	for i in range(62):
		var x:=float(i)*.46-13.9
		var z:=-4.4-sin(x*.19)*.87
		var h:=rng.randf_range(.16,.63)
		var stone:=add(sn,Vector3(x,-.10+h*.35,z+rng.randf_range(-.52,.28)),Vector3(rng.randf_range(.56,1.58),h,rng.randf_range(1.16,2.77)),colors[i%4],gr)
		stone.rotation.y=rng.randf_range(-.5,.5)
	var terr:=SurfaceTool.new();terr.begin(Mesh.PRIMITIVE_TRIANGLES);terr.set_smooth_group(-1)
	for x in range(-19,19):
		for j in range(10):
			var vv:Array[Vector3]=[]
			for ds:Vector2 in [Vector2(0,0),Vector2(1,0),Vector2(1,1),Vector2(0,1)]:
				var xx:=float(x)+ds.x;var r:=float(j)+ds.y
				var zz:=-5.2-r-sin(xx*.19)*.87;var yy:=r*.23+(sin(xx*.58+r*.8)*.27+sin(xx*1.14)*.16)*smoothstep(0.,3.,r)
				vv.append(Vector3(xx,yy+.13,zz))
			for n in [0,2,1,0,3,2]:terr.add_vertex(vv[n])
	terr.generate_normals();add(terr.commit(),Vector3.ZERO,Vector3.ONE,stone_geo("706a47"),gr)
	var reed_mesh:=CylinderMesh.new();reed_mesh.radial_segments=5;reed_mesh.top_radius=.002;reed_mesh.bottom_radius=.019;reed_mesh.height=1.
	var reed_heads:=SphereMesh.new();reed_heads.radial_segments=6;reed_heads.rings=4
	for i in range(155):
		var x:=rng.randf_range(-14.8,13.7);var z:=-4.05-sin(x*.19)*.87+rng.randf_range(-1.5,.34)
		var h:=rng.randf_range(.5,1.52);var lean:=rng.randf_range(-.16,.28)
		var p0:=Vector3(x,h*.48-.06,z)
		var reed:=add(reed_mesh,p0,Vector3(1,h,1),mat(["59643a","848252","657240","968456"][i%4]),gr);reed.rotation.z=lean
		if i%3==0: add(reed_heads,p0+Vector3(-sin(lean)*h*.50,h*.52,0),Vector3(.075,.28,.071),colors[1],gr)
	return gr
func make_birds(p:Node3D)->Node3D:
	var flock:=Node3D.new();p.add_child(flock)
	var m:=mat("e4e3d9");var tip:=mat("5b625c")
	var obj:=SphereMesh.new();obj.radial_segments=10;obj.rings=5
	for i in range(4):
		var body:=Node3D.new();flock.add_child(body);birds.append(body)
		add(obj,Vector3(0,0,.025),Vector3(.09,.09,.42),m,body)
		for side in [-1.,1.]:
			var wing:=Node3D.new();body.add_child(wing)
			var inner:=add(obj,Vector3(side*.15,.015,-.008),Vector3(.35,.035,.115),m,wing);inner.rotation.y=side*.17
			var outer:=add(obj,Vector3(side*.37,.02,-.072),Vector3(.27,.024,.065),tip,wing);outer.rotation.y=side*.33
	return flock
func ss(a:float,b:float,t:float)->float:
	return smoothstep(a,b,t)
func spray_tick(node:MultiMeshInstance3D,pt:Vector3,age:float,power:float,seed0:int)->void:
	var valid:=age>=0. and age<1.35
	node.visible=valid
	if not valid: return
	rng.seed=seed0
	var mm:=node.multimesh
	for i in range(mm.instance_count):
		var t:=age-rng.randf_range(0.,.13)
		var ang:=rng.randf_range(0.,TAU)
		var r:=rng.randf_range(.55,3.0)
		var dy:=rng.randf_range(1.0,4.1)
		var start:=Vector3(rng.randf_range(-.8,.8),rng.randf_range(.06,.66),rng.randf_range(-.62,.62))
		var b:=rng.randf_range(.055,.26)*sqrt(power)
		var fade:=clampf(minf(t*34.,(1.3-t)*5.),0.,1.)
		var pos:=pt+start+Vector3(cos(ang)*r*t,dy*t-t*t*4.0,sin(ang)*r*t)*power
		var sz:=maxf(.00001,b*fade*(1.+.45*t)) if pos.y>.03 else .00001
		mm.set_instance_transform(i,Transform3D(Basis.from_scale(Vector3(sz,sz*1.17,sz)),pos))
		mm.set_instance_color(i,Color(.86,.93,1.,fade))
func shard_tick(pt:Vector3,age:float,power:float,legend:bool)->void:
	shards.visible=age>=0. and age<1.25
	if not shards.visible: return
	rng.seed=1742 if legend else 10002
	var mm:=shards.multimesh
	for i in range(mm.instance_count):
		var t:=maxf(age-rng.randf_range(0.,.10),0.)
		var start:=Vector3(rng.randf_range(-.98,.98),rng.randf_range(-.30,.48),rng.randf_range(-.54,.54))
		var vel:=Vector3(rng.randf_range(-1.85,1.85),rng.randf_range(.6,3.1),rng.randf_range(-1.85,1.85))*power
		var pos:=pt+start+vel*t+Vector3.DOWN*t*t*4.9
		var s:=rng.randf_range(.10,.45)*(1.35 if i<6 else .76)
		var rot:=Basis(Vector3(1,.7,.4).normalized(), rng.randf_range(0.,TAU)+t*rng.randf_range(-8.,8.))
		mm.set_instance_transform(i,Transform3D(rot.scaled(Vector3(.63*s,s,.78*s) if pos.y>.02 else Vector3.ONE*.00001),pos))
func build_props()->void:
	props=Node3D.new();stage.add_child(props)
	hull=make_hull(props)
	base=load_glb(lib.path_join("rock-base.glb"),props,O)
	arch=load_glb(lib.path_join("arch-span.glb"),props,O)
	modern=load_glb(lib.path_join("rock-now.glb"),props,O)
	var sm:=SphereMesh.new();sm.radial_segments=9;sm.rings=5
	plug=Node3D.new();props.add_child(plug);plug.position=ARC+Vector3(0,.59,0)
	var rock:=stone_geo("a6957a")
	for pos in [Vector3(.02,0,.01),Vector3(.37,.09,-.36),Vector3(-.4,-.2,.4),Vector3(.30,.32,-.3),Vector3(-.28,.51,.28),Vector3(-.56,.00,.57)]:
		var k:=add(sm,pos,Vector3(1.48,1.80,1.60),rock,plug);k.rotation.y=pos.x*1.4
	rng.seed=719
	river=willow_bank(props)
	var fs:=SphereMesh.new();fs.radial_segments=5;fs.rings=3
	var foam:=StandardMaterial3D.new();foam.albedo_color=Color(.82,.90,.92);foam.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED;foam.roughness=.48;foam.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA;foam.vertex_color_use_as_albedo=true
	spray=scatter(props,150,fs,foam)
	shards=scatter(props,26,sm,mat("ab987c"))
	gull=make_birds(props)
	var foam_shader:=Shader.new()
	foam_shader.code="""shader_type spatial;
render_mode unshaded, shadows_disabled, blend_mix, cull_disabled, depth_draw_never;
uniform float t; uniform float mood; uniform float crest=0.;
uniform vec2 boat; uniform vec2 across; uniform float wake; uniform vec2 island;
varying vec2 pos;
float tr(float a){return abs(fract(a)-.5)*2.;}
void vertex(){pos=(MODEL_MATRIX*vec4(VERTEX,1)).xz;}
void fragment(){
vec2 p=pos-island;
float sea=clamp(1.-length(p)*.025,0.,1.);
float f=.13*sin(pos.x*1.95+sin(pos.y*.8)*1.21)+.08*sin(pos.y*2.93+pos.x*2.51);
float phase=dot(p,across)*(.59+mood*.19)+f+t*(.56+mood*.31);
float rip=smoothstep(.82,.98,tr(phase))*(.42+.55*sin(length(p)*.26+pos.x*.6)*sin(pos.y*.55));
float shore=1.-smoothstep(0.,1.70,abs(length((p+vec2(1.9,-.8))*vec2(.76,1.))-4.91));
float crestLine=exp(-pow(abs(dot(p,across)-(1.3-crest*7.))*1.45,2.))*exp(-pow(length(p)*.11,3.))*smoothstep(.02,.24,crest)*(1.-smoothstep(.66,1.,crest));
vec2 op=pos-boat;
float ahead=dot(op,across);
float side=abs(dot(op,vec2(across.y,-across.x)));
float bow=exp(-pow(abs(length(vec2(side,ahead*.58))-.76)*4.9,2.))*(1.-smoothstep(-.3,.58,ahead));
float wedge=exp(-pow(abs(side-(.24+.38*ahead))*3.1,2.))*smoothstep(.16,1.35,ahead)*(1.-smoothstep(1.3,9.2,ahead));
float froth=max(max(rip*(.025+mood*.23)*sea,shore*rip*.26),crestLine*.57)+wake*(bow*.6+wedge*.55)*(.72+.24*f);
ALBEDO=mix(vec3(.51,.71,.72),vec3(.89,.92,.88),clamp(mood*.65+.32,0.,1.));ALPHA=clamp(froth,0.,.83);
}
"""
	water_foam=ShaderMaterial.new();water_foam.shader=foam_shader
	water_foam.set_shader_parameter("across",Vector2(ACROSS.x,ACROSS.z));water_foam.set_shader_parameter("island",Vector2(ARC.x,ARC.z))
	var tm:=PlaneMesh.new();tm.size=Vector2(87,87)
	waves=add(tm,ARC+Vector3(0,.021,0),Vector3.ONE,water_foam,props)
	(waves as MeshInstance3D).cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
func setup_people()->void:
	var files=["03-chubasquero-raquero-robusta-marino.glb","04-chubasquero-raquero-base-nina-mostaza.glb"]
	for f in files:
		var person:=load_glb(lib.path_join(f),props,Vector3.ZERO)
		people.append(person)
		var aa:=person.find_children("*","AnimationPlayer",true,false)
		if not aa.is_empty():
			var anim:=aa[0] as AnimationPlayer
			players.append(anim)
			anim.play("hablar")
			anim.pause()
		for n in person.find_children("*","MeshInstance3D",true,false):
			var mi:=n as MeshInstance3D
			for i in range(mi.mesh.get_surface_count()):
				var am:=mi.get_active_material(i) as StandardMaterial3D
				if am: am.vertex_color_use_as_albedo=true
func update_people(on:bool,t:float)->void:
	for i in range(people.size()):
		var n:=people[i]
		n.visible=on
		if not on:continue
		var x:=2670.75+2.30*i
		var z:=-618.10+.23*i
		var ground:=wm._ground_at(Vector2(x,z))
		n.position=Vector3(x,ground.y+.01,z)
		n.rotation.y=(-.41 if i==1 else .44) + .14*sin(t*.81+i*2.0)
		if i<players.size():
			players[i].seek(fposmod(t*.62+float(i)*2.23,6.95),true)
func setup_breakers()->void:
	var plane:=PlaneMesh.new()
	plane.size=Vector2(83.,83.)
	plane.subdivide_width=150
	plane.subdivide_depth=150
	crest_mat=ShaderMaterial.new()
	crest_mat.shader=load("res://scripts/filming/StormSea.gdshader")
	crest_mat.set_shader_parameter("origin",Vector2(ARC.x,ARC.z))
	crest_mesh=add(plane,ARC+Vector3(0,.045,0),Vector3.ONE,crest_mat,props)
	crest_mesh.custom_aabb=AABB(Vector3(-43,-2,-43),Vector3(86,11,86))
	crest_mesh.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var ps:=SphereMesh.new();ps.radial_segments=5;ps.rings=3
	var pm:=StandardMaterial3D.new();pm.albedo_color=Color(.77,.86,.84);pm.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED;pm.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA;pm.vertex_color_use_as_albedo=true
	plume=scatter(props,510,ps,pm)
func breakers(t:float,on:bool)->void:
	crest_mesh.visible=on
	plume.visible=on
	if not on:return
	crest_mat.set_shader_parameter("tm",t)
	var step:=Vector3(.768,0.,.64)
	var mm:=plume.multimesh
	for i in range(mm.instance_count):
		var group:=i/170
		var birth:=2.15+float(group)*4.65
		var age:=t-birth
		rng.seed=52491+i*179
		var rt:=age-rng.randf_range(-.03,.37)
		var spread:=rng.randf_range(-1.0,1.0)
		var velocity:=rng.randf_range(4.7,12.0)*(1.+.14*group)
		var h:=rng.randf_range(.18,1.6)
		var loc:=ARC+sea_dir*(3.0 + rng.randf_range(-.9,1.2)) + step*(spread*(1.2+2.8*rt))
		loc+= (sea_dir*.32+step*.55)*rt*rng.randf_range(1.7,6.3)
		loc.y=h+rt*velocity-rt*rt*7.4
		var fade:=smoothstep(-.02,.12,rt)*(1.-smoothstep(.45,1.45,rt))
		var drop:=rng.randf_range(.016,.22)*sqrt(fade)*(1.+.4*rt)
		if rt<=0. or loc.y<.07 or rt>1.6: drop=.00001
		mm.set_instance_transform(i,Transform3D(Basis.from_scale(Vector3(maxf(drop,.00001),maxf(.00001,drop*(1.12+.48*velocity/10.)),maxf(drop,.00001))),loc))
		mm.set_instance_color(i,Color(.88,.96,.95,fade*.95))
func sample(shot:Dictionary,t:float,u:float)->void:
	var k:=str(shot.get("type",""));var eye:=v(shot["eye"]).lerp(v(shot.get("end",shot["eye"])),u)
	var aim:=v(shot["aim"]).lerp(v(shot.get("aim_end",shot["aim"])),u)
	cam.position=eye
	cam.set_perspective(lerpf(float(shot["fov"]),float(shot.get("fov_end",shot["fov"])),u),float(shot.get("near",.08)),float(shot.get("far",950. if near_mode!="flight" else 5500.)))
	cam.look_at(aim,Vector3.FORWARD if shot.get("top",false) else Vector3.UP)
	cam.reset_physics_interpolation()
	if near_mode=="flight":
		if sea: sea.set_shader_parameter("frozen_phase",t*.8+25.)
		return
	var hist:=float(shot.get("hist",0.));var storm:=float(shot.get("storm",0.));var endstorm:=float(shot.get("endstorm",storm))
	storm=lerpf(storm,endstorm,u)
	var shot_t:=t+float(shot.get("offset",0.))
	var hit:=float(shot.get("hit",999.));var age:=shot_t-hit
	var quiet:=k=="quiet"
	var impact:=k=="hit"
	var temp:=k=="storm"
	var isriver:=k=="river"
	breakers(shot_t,temp)
	update_people(bool(shot.get("actor",false)),shot_t)
	env.fog_sky_affect=.80*storm
	env.fog_light_color=Color(.62,.72,.78).lerp(Color(.24,.31,.36),storm)
	env.adjustment_enabled=true
	env.adjustment_saturation=1.-.38*storm-.24*hist
	env.adjustment_contrast=1.+.08*storm
	sea.set_shader_parameter("sea_color",Color(.045,.18,.224))
	for nd in buildings: nd.visible=hist<.49 or k=="storm"
	var sailing:=k=="boat" or impact or isriver
	var show_current:=quiet
	base.visible=not show_current and not isriver
	modern.visible=show_current and not isriver
	arch.visible=not show_current and not isriver and (not temp or age<.42)
	arch.position=O+Vector3(0.,-maxf(0.,age)*maxf(0.,age)*8.2,0.) if temp else O
	arch.rotation.z=maxf(0.,age)*.58 if temp else 0.
	# None of the authentic rock transforms changes between match cuts.
	plug.visible=(impact and age<0.) or k=="boat"
	river.visible=isriver
	hull.visible=sailing
	var speed:=1.1 if not impact else 2.15
	var bob:=sin(t*3.30)*(.049+.065*storm)+sin(t*1.7)*.026
	var boat_origin:=v(shot.get("boat",[ARC.x,0.,ARC.z]))
	var boat_stop:=v(shot.get("boat_end",shot.get("boat",[ARC.x,0.,ARC.z])))
	var boat_pos:=boat_origin.lerp(boat_stop,u)
	if impact:
		var d:=maxf(.93,2.03-age*speed)
		if age>.18: d=maxf(.85,1.39+(age-.18)*1.27)
		boat_pos=ARC+ACROSS*d
		if age>.18: boat_pos+=Vector3(.684,0,-.729)*(age-.18)*.68
	if isriver: boat_pos=river.position+Vector3(lerpf(-3.2,4.1,u),0.,-.82)
	hull.position=boat_pos+Vector3(0,bob+.06,0)
	hull.rotation=Vector3(sin(t*2.8)*(.036+.07*storm),-2.324+(age*.21 if impact and age>.05 else 0.),sin(t*3.9+.41)*(.075+.05*storm))
	if isriver: hull.rotation.y=1.42
	env.fog_light_color=Color(.71,.81,.88).lerp(Color(.37,.45,.49),storm*.72+hist*.23)
	env.fog_density=.00003+storm*.00037+hist*.00008
	env.ambient_light_color=Color(.77,.78,.77).lerp(Color(.61,.68,.72),storm*.90+hist*.1)
	env.ambient_light_energy=.56-.21*storm
	sun.light_energy=.81-.50*storm+.15*hist
	sun.light_color=Color.WHITE.lerp(Color(1.,.80,.58),hist*.74).lerp(Color(.71,.79,.92),storm*.65)
	if sea:
		sea.set_shader_parameter("sea_color",Color(.091,.206,.185) if isriver else Color(.058,.24,.315).lerp(Color(.065,.178,.204),storm*.95+hist*.34))
		sea.set_shader_parameter("frozen_phase",t*(1.1 if temp else .67)+23.)
	waves.position=(river.position if isriver else ARC)+Vector3(0,.021,0)
	water_foam.set_shader_parameter("island",Vector2(waves.position.x,waves.position.z))
	water_foam.set_shader_parameter("t",t)
	water_foam.set_shader_parameter("mood",storm)
	water_foam.set_shader_parameter("crest",clampf((age+.61)*.77,0.,1.) if temp else 0.)
	water_foam.set_shader_parameter("boat",Vector2(boat_pos.x,boat_pos.z))
	water_foam.set_shader_parameter("wake",.91 if sailing else 0.)
	water_foam.set_shader_parameter("across",Vector2(-1.,0.) if isriver else Vector2(ACROSS.x,ACROSS.z))
	waves.visible=not temp
	spray_tick(spray,ARC+ACROSS*(1.20 if impact else .45),age+.04,1.0 if impact else 1.98, 276319 if temp else 9172)
	shard_tick(ARC+Vector3(0,1.21 if impact else 1.92,0),age,1.0 if impact else .84,impact)
	gull.visible=quiet
	if quiet:
		for i in range(birds.size()):
			var b:=birds[i];var a:=i*.85+t*.16
			b.position=ARC+Vector3((i-1.5)*1.83-t*1.39,4.7+i*.66+sin(a*1.7)*.44,-10.5-(i%2)*3.+t*.94)
			b.rotation=Vector3(.05,.68,.13*sin(a))
			b.get_child(1).rotation.z=sin(t*7.5+i*1.29)*.44
			b.get_child(2).rotation.z=-sin(t*7.5+i*1.29)*.44
func torre_y(xz:Vector2,a:Array)->float:
	var xx:=clampi(int((xz.x-2308.)/5.),0,84)
	var zz:=clampi(int((xz.y+485.)/5.),0,84)
	return float(a[zz][xx])
func torre_mesh(raw:Array,kind:String,h_data:Array)->void:
	var poly:=PackedVector2Array()
	var ctr:=Vector2.ZERO
	for r in raw:
		var v2:=Vector2(float(r[0]),float(r[1]));poly.append(v2);ctr+=v2
	ctr/=poly.size()
	var rock:=kind=="peña"
	var quay:=kind=="muelle"
	var degrees:=Geometry2D.triangulate_polygon(poly)
	if degrees.size()<3:return
	var top:=PackedVector3Array()
	for i in range(poly.size()):
		var xy:=poly[i]
		var h:=1.15+torre_y(xy,h_data)*.72+sin(i*3.1)*.24 if rock else (1.85 if quay else (6.35 if kind=="casa" else 4.9))
		top.append(Vector3(xy.x,h,xy.y))
	var msh:=SurfaceTool.new();msh.begin(Mesh.PRIMITIVE_TRIANGLES);msh.set_smooth_group(-1)
	for i in range(0,degrees.size(),3):
		for j in [0,1,2]: msh.add_vertex(top[degrees[i+j]])
	msh.generate_normals()
	var color:="786c53" if rock else ("959486" if quay else ("8d5945" if kind=="casa" else "c6beb0"))
	var tm:=mat(color);tm.cull_mode=BaseMaterial3D.CULL_DISABLED
	add(msh.commit(),Vector3.ZERO,Vector3.ONE,tm,stage)
	msh=SurfaceTool.new();msh.begin(Mesh.PRIMITIVE_TRIANGLES);msh.set_smooth_group(-1)
	for i in range(poly.size()):
		var j:=(i+1)%poly.size();var a:=top[i];var b:=top[j]
		var yy:=(-.48 if rock else (0.52 if quay else 1.7))
		var aa:=Vector3(a.x,yy,a.z);var bb:=Vector3(b.x,yy,b.z)
		if rock:
			aa.x+=(a.x-ctr.x)*.082;aa.z+=(a.z-ctr.y)*.082;bb.x+=(b.x-ctr.x)*.082;bb.z+=(b.z-ctr.y)*.082
		for pt in [a,b,aa,b,bb,aa]:msh.add_vertex(pt)
	msh.generate_normals()
	var side:=stone_geo("74695a") if rock else mat("a09d8d" if quay else "d5d0bc")
	if side is StandardMaterial3D: side.cull_mode=BaseMaterial3D.CULL_DISABLED
	add(msh.commit(),Vector3.ZERO,Vector3.ONE,side,stage)
func setup_torre()->void:
	var js:Variant=JSON.parse_string(FileAccess.get_file_as_string(lib.path_join("isla-torre.json")))
	if js is Dictionary:
		for k in ["peña","muelle","casa","pabellón"]: torre_mesh(js[k],k,js["cotas"])
func run()->void:
	var args:=OS.get_cmdline_user_args()
	if args.size()<7: push_error("plan outdir assets width fps mode [shot ids] [from:to]");quit(3);return
	outdir=args[1];lib=args[2];n_width=int(args[3]);var fps:=int(args[4]);near_mode=args[5];var names:=args[6].split(",");var span:=args[7].split(":") if args.size()>7 else PackedStringArray()
	var val:Variant=JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not val is Array:quit(8);return
	var list:Array=val
	var filtered:Array=list.filter(func(s:Dictionary)->bool: return names.has(s["id"]) or names.has("all"))
	DirAccess.make_dir_recursive_absolute(outdir)
	vp=SubViewport.new();vp.own_world_3d=true;vp.size=Vector2i(n_width,roundi(n_width*16./9.));vp.render_target_update_mode=SubViewport.UPDATE_DISABLED;vp.use_occlusion_culling=false
	root.add_child(vp);stage=Node3D.new();vp.add_child(stage)
	wm=WorldManager.new();stage.add_child(wm);wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"),0,false)
	wm._occlusion_enabled=false
	wm._near_radius=410. if near_mode=="flight" else 375.
	wm._mid_radius=1320. if near_mode=="flight" else 760.
	wm._unload_radius=3500.
	wm._auto_facade_radius=118.
	wm._max_loads_per_frame=5
	wm._layer_flags["pois"]=false
	wm._layer_flags["auto_facades"]=false
	sea=wm._overview._sea_mi.material_override as ShaderMaterial
	sun=DirectionalLight3D.new();sun.rotation_degrees=DAY.SUN_ROTATION;sun.light_energy=DAY.SUN_ENERGY;sun.shadow_enabled=false;sun.directional_shadow_max_distance=70.;sun.directional_shadow_mode=DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS;stage.add_child(sun)
	var e:=WorldEnvironment.new();env=DAY.make_environment();e.environment=env;stage.add_child(e)
	cam=Camera3D.new();cam.physics_interpolation_mode=Node.PHYSICS_INTERPOLATION_MODE_OFF;stage.add_child(cam);cam.make_current()
	var f0:=Vector3(2680,8,-557) if near_mode!="flight" else v(filtered[0]["eye"])
	wm.update_streaming(f0,true)
	for i in range(5):
		wm.update_streaming(f0,false,Vector3.ZERO,Vector2(-.4,-.9))
		await process_frame
	if near_mode=="flight":
		wm.update_streaming(Vector3(2060,3,-1350),true)
		for j in range(4):
			wm.update_streaming(Vector3(2060,3,-1350),false,Vector3.ZERO,Vector2(-.3,-.8))
			await process_frame
	if near_mode=="flight":
		wm.update_streaming(Vector3(2675,10,-620),true)
		for j in range(6):
			wm.update_streaming(Vector3(2675,10,-620),false,Vector3.ZERO,Vector2(-.2,.8))
			await process_frame
	print("EP09_LOADED ",wm._loaded_chunks.keys())
	if near_mode!="flight":
		build_props()
		setup_breakers()
		if filtered.any(func(s:Dictionary)->bool: return bool(s.get("actor",false))): setup_people()
	var old_mat:=wm._overview._overview_mi.get_active_material(0) as ShaderMaterial
	var coast_mat:=ShaderMaterial.new()
	coast_mat.shader=load("res://scripts/filming/Coast09.gdshader")
	coast_mat.set_shader_parameter("pereda_grass",old_mat.get_shader_parameter("pereda_grass"))
	coast_mat.set_shader_parameter("grains",old_mat.get_shader_parameter("coast_grains"))
	coast_mat.set_shader_parameter("cliffs",old_mat.get_shader_parameter("magdalena_coast_mask"))
	var overview_mat:=coast_mat.duplicate() as ShaderMaterial
	overview_mat.set_shader_parameter("use_mask",true)
	overview_mat.set_shader_parameter("mask",old_mat.get_shader_parameter("chunk_mask_tex"))
	wm._overview._overview_mi.material_override=overview_mat
	for n:Node in wm.get_children():
		if not n is WorldChunk: continue
		var c:=n as WorldChunk
		for part in c.get_children():
			if part is Node3D: part.visible=false
		if c._terrain_canopy!=null: c._terrain_canopy.visible=true
		if c._buildings_mi!=null:
			c._buildings_mi.visible=true
			buildings.append(c._buildings_mi)
		if c._zone_overlay!=null:
			c._zone_overlay.visible=true
			buildings.append(c._zone_overlay)
		if c._roads_major_mi!=null: c._roads_major_mi.visible=true
		if c._roads_minor_mi!=null: c._roads_minor_mi.visible=true
		if c._terrain_mi!=null:
			c._terrain_mi.material_override=coast_mat
			c._terrain_mi.visible=true
			wm._overview.set_chunk_loaded(c.cx,c.cy,true)
		else:
			wm._overview.set_chunk_loaded(c.cx,c.cy,false)
	wm._overview.flush_mask_texture()

	setup_torre()
	if near_mode=="flight":
		load_glb(lib.path_join("rock-base.glb"),stage,O)
		load_glb(lib.path_join("arch-span.glb"),stage,O)
		# Keep the lighthouse at its native location whether the streaming anchor loaded the zone or not.
		var faro_chunk:=wm._loaded_chunks.get(Vector2i(31,18)) as WorldChunk
		if faro_chunk==null or faro_chunk._zone_overlay==null:
			var faro_path:=WorldDataLoader.resolve_repo_path("assets/biblioteca/local/sardinero/cabo_mayor/modelos/faro_cabo_mayor.glb")
			load_glb(faro_path,stage,Vector3(874.5,0.,-3141.))

	for s:Dictionary in filtered:
		var id:=str(s["id"])
		DirAccess.make_dir_recursive_absolute(outdir.path_join(id))
		var len:=roundi(float(s["secs"])*fps)
		var range0:=0;var range1:=len-1
		if span.size()==2:
			range0=clampi(int(span[0]),0,len-1);range1=clampi(int(span[1]),range0,len-1)
		for i in range(range0,range1+1):
			var path:=outdir.path_join(id).path_join("%04d.jpg"%i)
			if FileAccess.file_exists(path):continue
			var t:=float(i)/float(fps);var u:=float(i)/float(maxi(1,len-1));u=lerpf(u,smoothstep(0.,1.,u),.22)
			sample(s,t,u)
			if frames_saved==0: print("EP09 scene staged ",id," ",i)
			vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
			await process_frame
			if frames_saved==0: print("EP09 readback begins ",id," ",i)
			var img:=vp.get_texture().get_image()
			if img.save_jpg(path,.93)!=OK:quit(5);return
			frames_saved+=1
			if (i%12)==0 or frames_saved<12: print("EP09_FRAME ",id," ",i," ",Time.get_ticks_msec())
	quit()
