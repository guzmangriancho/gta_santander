extends Node3D
var hull:Node3D
var historic_gate:Node3D
var modern_gate:Node3D
var age_props:Node3D
var inside:MeshInstance3D
var outside:MeshInstance3D
var pump:Node3D
var rotor:Node3D
var water:ShaderMaterial
var wood:ShaderMaterial
var paint:ShaderMaterial
var steel:StandardMaterial3D
var cream:StandardMaterial3D
var tar:ShaderMaterial
var stone:ShaderMaterial
var brass:StandardMaterial3D
var inset:StandardMaterial3D
var rng:=RandomNumberGenerator.new()
var unit:=BoxMesh.new()
var birds:Array[Node3D]=[]
const POINT:=Vector3(882.9,0,13.0)
const GATE:=131.6
const FLOOD:=3.29
const DRAIN:=0.19
func _ready() -> void:
 position=POINT
 rotation.y=-atan(0.172)
 rng.seed=1908
 wood=skin(Color("514338"),Color("997a59"),Vector3(2.5,6.8,2.2),0.90)
 tar=skin(Color("18252a"),Color("526063"),Vector3(1.8,7.0,2.0),0.55)
 paint=skin(Color("4b2928"),Color("9a5241"),Vector3(0.95,5.3,2.5),0.78)
 stone=skin(Color("77746c"),Color("aca294"),Vector3(3.2,5.5,3.6),0.95)
 steel=flat("3b4240",0.59,0.45)
 cream=flat("ddd3b3",0.77,0.07)
 brass=flat("9d7644",0.42,0.62)
 inset=flat("192725",0.35,0.16)
 water=water_material()
 age_props=Node3D.new(); age_props.name="Gamazo_1908_Recreacion"; add_child(age_props)
 modern_gate=gate(false,self)
 historic_gate=gate(true,age_props)
 historic_gate.name="BarcoPuerta_Madera"
 hull=build_ship(age_props)
 hull.name="Vapor_Mercante_Generico"
 inside=zone_mesh(0.3,GATE-0.7,17.0,water,age_props)
 inside.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
 outside=zone_mesh(GATE-.71,211.,32.,water,self)
 outside.hide()
 outside.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
 for i in range(28):
  var x:=40.0+2.16*i
  box(Vector3(x,.99,0),Vector3(.69,.48,1.14),wood,age_props)
  box(Vector3(x,1.21,0),Vector3(.63,.10,.95),tar,age_props)
  if i%3==0:
   for j in [-1.0,1.0]:
    box(Vector3(x,.81,j*4.58),Vector3(.75,.29,.64),stone,age_props)
 var chimney:=Node3D.new(); chimney.position=Vector3(96.4,3.39,-30.2); age_props.add_child(chimney)
 var masonry:=skin(Color("574037"),Color("ad755c"),Vector3(5.1,8.8,5.1),.90)
 box(Vector3(0,.43,0),Vector3(2.72,.86,2.72),stone,chimney)
 var stack:=CylinderMesh.new(); stack.radial_segments=8; stack.rings=5; stack.top_radius=.65; stack.bottom_radius=1.09; stack.height=17.4
 put(stack,Vector3(0,9.43,0),Vector3.ONE,masonry,chimney)
 pipe(Vector3(0,17.56,0),Vector3(0,18.25,0),.77,masonry,chimney,8)
 pipe(Vector3(0,18.25,0),Vector3(0,18.39,0),.64,tar,chimney,8)
 build_pump()
 for i in range(3):
  var b:=Node3D.new(); b.name="Ave_"+str(i); add_child(b); birds.append(b)
  var body:=SphereMesh.new(); body.radius=.14; body.height=.28; body.radial_segments=8; body.rings=4
  put(body,Vector3.ZERO,Vector3(2.5,0.55,1.0),cream,b)
  for side in [-1,1]:
   var wing:=Node3D.new(); b.add_child(wing)
   var st:=SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
   for v:Vector3 in [Vector3(.15,0,0),Vector3(-.15,0,0),Vector3(-.22,.09,side*.42),Vector3(.15,0,0),Vector3(-.22,.09,side*.42),Vector3(-.39,.06,side*.79),Vector3(-.39,.06,side*.79),Vector3(-.22,.09,side*.42),Vector3(.02,.04,side*.57)]: st.add_vertex(v)
   st.generate_normals()
   var m:=cream.duplicate() as StandardMaterial3D; m.cull_mode=BaseMaterial3D.CULL_DISABLED
   put(st.commit(),Vector3.ZERO,Vector3.ONE,m,wing)
func flat(s:String,r:float,metal:float=0.0) -> StandardMaterial3D:
 var mat:=StandardMaterial3D.new(); mat.albedo_color=Color(s); mat.roughness=r; mat.metallic=metal; return mat
func skin(a:Color,b:Color,freq:Vector3,rough:float) -> ShaderMaterial:
 var sh:=Shader.new()
 sh.code="""shader_type spatial;
 render_mode cull_disabled;
 uniform vec4 a:source_color; uniform vec4 b:source_color;
 uniform vec3 frequency; uniform float rough;
 varying vec3 wp;
 float h(vec3 p){return fract(sin(dot(p,vec3(21.43,53.15,31.12)))*49417.375);}
 float no(vec3 p){vec3 i=floor(p),f=fract(p); f=f*f*(3.0-2.0*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
 void vertex(){wp=VERTEX;}
 void fragment(){vec3 q=wp*frequency;float n=.38*no(q)+.48*no(q*6.0)+.14*no(q*27.0); ALBEDO=mix(a.rgb,b.rgb,n); ROUGHNESS=rough; SPECULAR=.31;}
 """
 var mat:=ShaderMaterial.new(); mat.shader=sh
 mat.set_shader_parameter("a",a); mat.set_shader_parameter("b",b); mat.set_shader_parameter("frequency",freq); mat.set_shader_parameter("rough",rough)
 return mat
func water_material() -> ShaderMaterial:
 var sh:=Shader.new()
 sh.code="""shader_type spatial;
 render_mode cull_disabled,blend_mix,depth_draw_opaque;
 uniform float phase = 0.0;
 varying vec3 wp;
 float wave(vec2 p){return (sin(dot(p,vec2(.83,1.58))+phase*1.8)+sin(dot(p,vec2(-2.36,1.17))-phase*2.04)*.43+sin(dot(p,vec2(5.22,.34))+phase*2.6)*.14);}
 void vertex(){wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
 void fragment(){
 vec2 p=wp.xz; float l=wave(p); vec2 g=vec2(wave(p+vec2(.04,0))-l,wave(p+vec2(0,.04))-l);
 vec3 wn=normalize(vec3(-g.x*.55,1.0,-g.y*.55)); vec3 n=(VIEW_MATRIX*vec4(wn,0.0)).xyz; NORMAL=n;
 float fres=pow(1.0-max(dot(n,VIEW),0.0),3.2);float fleck=pow(max(l*.67,0.0),11.0);
 ALBEDO=mix(vec3(.026,.081,.076),vec3(.18,.285,.290),fres)+fleck*.017;
 ROUGHNESS=.26; SPECULAR=.53; METALLIC=.12; ALPHA=.88+fres*.09;
 }
 """
 var m:=ShaderMaterial.new(); m.shader=sh; return m
func put(mesh:Mesh,p:Vector3,s:Vector3,m:Material,parent:Node3D) -> MeshInstance3D:
 var n:=MeshInstance3D.new(); n.mesh=mesh; n.position=p; n.scale=s; n.material_override=m; parent.add_child(n); return n
func box(p:Vector3,s:Vector3,m:Material,r:Node3D) -> MeshInstance3D: return put(unit,p,s,m,r)
func pipe(a:Vector3,b:Vector3,r:float,m:Material,par:Node3D,segments:=10) -> MeshInstance3D:
 var mesh:=CylinderMesh.new(); mesh.top_radius=r; mesh.bottom_radius=r; mesh.height=a.distance_to(b); mesh.radial_segments=segments; mesh.rings=0
 var n:=put(mesh,(a+b)*.5,Vector3.ONE,m,par)
 n.basis=Basis(Quaternion(Vector3.UP,(b-a).normalized()))
 return n
func gate(old:bool,par:Node3D) -> Node3D:
 var n:=Node3D.new(); n.position=Vector3(GATE,0,0); par.add_child(n)
 var w:=7.44
 for i in range(19):
  var z:=lerpf(-w,w,(i+.5)/19.0)
  var end_curve:=pow(absf(z)/w,3.0)
  var body=box(Vector3(.11+end_curve*.65,1.84+end_curve*.34,z),Vector3(2.22-end_curve*.54,3.63-end_curve*.70,2.0*w/19.0+.013),wood if old else paint,n)
  if old:
   box(Vector3(-1.00+end_curve,.61,z),Vector3(.13,.29,.07),steel,n)
  else:
   box(Vector3(-1.02+end_curve,3.28,z),Vector3(.14,.46,.81),tar,n)
   if i%2==0:
    for y in [1.48,2.86]: box(Vector3(-1.08+end_curve,y,z),Vector3(.10,.07,.07),steel,n)
 box(Vector3(.36,3.78,0),Vector3(2.53,.26,14.82),wood if old else steel,n)
 for i in range(42):
  var z:=i*.34-6.95
  box(Vector3(.38,3.95,z),Vector3(2.32,.072,.32),wood if old else flat("a3a19a",.88),n)
 for x in [-.75,1.47]:
  for i in range(10):
   var z:=-7.19+i*1.58
   pipe(Vector3(x,3.90,z),Vector3(x,4.83,z),.037,steel,n,7)
  pipe(Vector3(x,4.83,-7.19),Vector3(x,4.83,7.1),.027,steel,n,7)
 if old:
  for x in [-.55,1.03]:
   for z in [-4.7,4.7]:
    pipe(Vector3(x,3.88,z),Vector3(x,4.34,z),.17,tar,n)
 return n
func hull_point(tx:float,ring:int,side:float) -> Vector3:
 var x:=lerpf(-24.4,22.7,tx)
 var width:=4.13*pow(maxf(sin(PI*tx),.045),.46)*(0.83+0.32*tx)
 if tx>.93: width*=lerpf(1.0,.66,(tx-.93)/.07)
 var y0:float=[-1.95,-1.77,-1.12,-.12,.72,1.70][ring]
 var bend:float=[.042,.23,.65,.91,1.0,.93][ring]
 return Vector3(x,y0+.76*pow(absf(2*tx-1),4.0),side*width*bend)
func build_ship(par:Node3D) -> Node3D:
 var n:=Node3D.new(); par.add_child(n)
 for k in [0,1]:
  var s:=SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES)
  s.set_smooth_group(0)
  for d in [-1.0,1.0]:
   for i in range(28):
    for j in range(0 if k==0 else 3,3 if k==0 else 5):
     var pa:=hull_point(i/28.0,j,d); var pb:=hull_point((i+1)/28.0,j,d); var pc:=hull_point(i/28.0,j+1,d); var pd:=hull_point((i+1)/28.0,j+1,d)
     var vs:=[pa,pb,pc,pb,pd,pc] if d>0 else [pa,pc,pb,pb,pc,pd]
     for v:Vector3 in vs:s.add_vertex(v)
  s.generate_normals(); put(s.commit(),Vector3.ZERO,Vector3.ONE,paint if k==0 else tar,n)
 var deck:=SurfaceTool.new(); deck.begin(Mesh.PRIMITIVE_TRIANGLES)
 for i in range(28):
  var a:=hull_point(i/28.0,5,-1.0); var b:=hull_point(i/28.0,5,1.0); var c:=hull_point((i+1)/28.0,5,-1.0); var d:=hull_point((i+1)/28.0,5,1.0)
  for v:Vector3 in [a,b,c,b,d,c]: deck.add_vertex(v+Vector3.UP*.02)
 deck.generate_normals(); put(deck.commit(),Vector3.ZERO,Vector3.ONE,wood,n)
 for side in [-1.0,1.0]:
  for i in range(1,19):
   var a:=hull_point(i/20.0,5,side)
   var b:=hull_point((i+1)/20.0,5,side)
   pipe(a,a+Vector3.UP*.81,.039,cream,n,6)
   pipe(a+Vector3.UP*.79,b+Vector3.UP*.79,.033,cream,n,6)
   pipe(a+Vector3.UP*.40,b+Vector3.UP*.40,.020,cream,n,6)
   var p:=hull_point(i/20.0,4,side); var q:=hull_point((i+1)/20.0,4,side)
   pipe(p,q,.062,cream,n,6)
  for i in range(7):
   var x:=-10.9+i*3.0
   box(Vector3(x,1.12,side*3.45),Vector3(.37,.17,.13),inset,n)
 for p in [Vector3(-9.8,1.99,0),Vector3(10.8,1.99,0)]:
  box(p,Vector3(5.65,.46,4.65),tar,n)
  for k in range(15):
   box(p+Vector3(k*.35-2.44,.27,0),Vector3(.33,.12,4.38),wood,n)
 box(Vector3(-2.75,2.45,0),Vector3(6.2,1.43,5.55),cream,n)
 box(Vector3(-3.1,3.75,0),Vector3(3.0,1.14,4.72),cream,n)
 box(Vector3(-3.1,4.37,0),Vector3(3.31,.19,5.02),tar,n)
 for z in [-1.59,-.80,0.0,.80,1.59]:
  box(Vector3(-4.62,3.88,z),Vector3(.075,.55,.56),inset,n)
 for z in [-2.37,2.37]:
  for x in [-3.79,-2.81,-1.97]:
   box(Vector3(x,3.87,z),Vector3(.55,.48,.065),inset,n)
 var stack:=pipe(Vector3(.95,2.05,0),Vector3(1.37,6.53,0),.68,tar,n,16)
 pipe(Vector3(1.26,5.52,0),Vector3(1.34,6.31,0),.70,paint,n,16)
 pipe(Vector3(1.34,6.30,0),Vector3(1.38,6.59,0),.73,steel,n,16)
 for x:float in [-15.6,14.95]:
  pipe(Vector3(x,1.70,0),Vector3(x+.31,8.17,0),.12,wood,n,9)
  pipe(Vector3(x+.12,5.43,0),Vector3(x+4.7,4.49,-.06),.075,wood,n,8)
  for z in [-3.0,3.0]: pipe(Vector3(x+.28,7.92,0),Vector3(x-.55,2.11,z),.018,steel,n,6)
 pipe(Vector3(-15.27,8.05,0),Vector3(15.23,8.05,0),.022,tar,n,5)
 return n
func zone_mesh(low:float,high:float,width:float,mat:Material,p:Node3D) -> MeshInstance3D:
 var st:=SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
 var out:=[Vector3(low,0,-width*.5),Vector3(high,0,-width*.5),Vector3(high,0,width*.5),Vector3(low,0,width*.5)]
 if low<.5:
  out.clear()
  for i in range(15):
   var a:=PI*.5+PI*i/14
   out.append(Vector3(9.1+cos(a)*8.92,0,sin(a)*width*.5))
  out.append(Vector3(high,0,-width*.5)); out.append(Vector3(high,0,width*.5))
 var ctr:=Vector3((low+high)*.5,0,0)
 for i in range(out.size()):
  for v:Vector3 in [ctr,out[i],out[(i+1)%out.size()]]: st.add_vertex(v)
 st.generate_normals()
 return put(st.commit(),Vector3.ZERO,Vector3.ONE,mat,p)
func build_pump() -> void:
 pump=Node3D.new(); pump.position=Vector3(202,-43,150); add_child(pump)
 for y in range(9):
  for x in range(22):
   var tone:=flat(["5f5344","665948","6d6050","756753","574e43"][rng.randi_range(0,4)],.94)
   box(Vector3(x*.61-6.5+(y%2)*.3,y*.37+.18,-2.3),Vector3(.60,.361,.245),tone,pump)
 box(Vector3(0,-.25,1.8),Vector3(14,.5,8.4),stone,pump)
 box(Vector3(0,3.58,1.25),Vector3(14,.42,8.4),tar,pump)
 for x in [-5.0,-2.4,.3,3.0,5.8]: box(Vector3(x,3.29,1.35),Vector3(.27,.30,8.0),wood,pump)
 box(Vector3(-6.81,1.7,1.33),Vector3(.24,3.4,8.5),stone,pump)
 var light:=OmniLight3D.new(); light.position=Vector3(-2.6,2.9,2.6); light.light_color=Color("ffdfb3"); light.light_energy=1.32; light.omni_range=8.8; pump.add_child(light)
 var rim:=OmniLight3D.new(); rim.position=Vector3(1.8,2.2,-1.08); rim.light_color=Color("cdd4c2"); rim.light_energy=.57; rim.omni_range=5.3; pump.add_child(rim)
 var iron:=flat("603d32",.56,.44)
 box(Vector3(1,.27,-.23),Vector3(3.4,.46,1.98),steel,pump)
 pipe(Vector3(1,.66,-.2),Vector3(1,1.66,-.2),.64,iron,pump,20)
 pipe(Vector3(1,1.45,-.2),Vector3(2.4,1.45,-.2),.27,iron,pump,16)
 pipe(Vector3(2.38,1.45,-.2),Vector3(2.83,1.07,-.24),.27,iron,pump,16)
 pipe(Vector3(2.82,1.07,-.24),Vector3(2.83,.10,-.24),.27,iron,pump,16)
 pipe(Vector3(.95,1.73,-.2),Vector3(.95,2.22,-.2),.19,brass,pump,12)
 pipe(Vector3(-.80,1.38,.02),Vector3(.70,1.38,.02),.095,brass,pump,12)
 rotor=Node3D.new(); rotor.position=Vector3(-1.15,1.42,.14); pump.add_child(rotor)
 var ring:=TorusMesh.new(); ring.inner_radius=.86; ring.outer_radius=1.02; ring.rings=28; ring.ring_segments=10
 put(ring,Vector3.ZERO,Vector3.ONE,steel,rotor).rotation.x=PI/2
 for i in range(6):
  var a:=TAU*i/6
  pipe(Vector3.ZERO,Vector3(cos(a)*.94,sin(a)*.94,0),.057,iron,rotor)
 pipe(Vector3(0,0,-.48),Vector3(0,0,.45),.145,steel,rotor,16)
func animate(t:float,which:String,era:bool) -> void:
 age_props.visible=era and which!="pump"; modern_gate.visible=not era
 pump.visible=which=="pump"
 rotor.rotation.z=t*3.0
 # Keep the floating caisson beyond the outer pier until aligned, then move axially.
 var align_gate:=smoothstep(23.45,26.3,t)
 var pull_gate:=smoothstep(26.05,29.03,t)
 var ballast:=smoothstep(29.0,30.88,t)
 historic_gate.position=Vector3(lerpf(171.,GATE,pull_gate),lerpf(.58,-.07,ballast),lerpf(15.25,0.,align_gate))
 historic_gate.rotation.y=1.26*(1-align_gate)
 var drain:=smoothstep(35.2,42.7,t)
 var w:=lerpf(FLOOD,DRAIN,drain)
 inside.position.y=w; inside.visible=drain<.98; inside.scale.z=lerpf(.79,1.24,inverse_lerp(DRAIN,FLOOD,w))
 outside.visible=era and which!="pump";outside.position.y=FLOOD-.006
 water.set_shader_parameter("phase",t)
 hull.position=Vector3(lerpf(145.0,73.0,smoothstep(14.36,24.05,t)),lerpf(3.72,3.12,smoothstep(36,42.85,t)),.9*(1-smoothstep(20,26.15,t)))
 hull.rotation.y=.010*(1-smoothstep(20,26.15,t))
 for n:Node3D in [age_props,modern_gate,historic_gate,hull,inside,outside,pump,rotor]:n.force_update_transform()
 for i in range(birds.size()):
  var b:=birds[i]; b.visible=not era and which in ["intro","dock_now","ret","end"]
  b.position=Vector3(120-(fmod(t*2.7+i*8.0,110)),10.2+i*1.38+sin(t*.9+i)*.41,27.0+i*5.5)
  for j in [1,2]: b.get_child(j).rotation.x=sin(t*11.8+i*2.23)*(1 if j==1 else -1)*.36
