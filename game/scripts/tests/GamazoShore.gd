extends Node3D
# Local film geometry aligned to PNOA and the published aerial of the works.
# Positive X is toward the bay; positive Z toward the outer apron and Duna.
var shore:Array = [Vector2(3,35.0),Vector2(31,34.7),Vector2(57,34.4),Vector2(88,34.8),Vector2(111,35.6),Vector2(124,36.3),Vector2(136.0,34.8),Vector2(145.2,31.4),Vector2(155.8,24.8),Vector2(159.6,21.2),Vector2(159.4,18.0),Vector2(154.8,17.2),Vector2(143.8,17.4),Vector2(136.5,16.7),Vector2(134.0,14.3),Vector2(133.6,8.15)]
var inner:Array = [Vector2(133.6,-8.15),Vector2(133.9,-13.4),Vector2(135.1,-16.75),Vector2(142.0,-16.6),Vector2(155.8,-16.0),Vector2(172.8,-15.4),Vector2(190.2,-14.9)]
var detail:Node3D
var period_detail:Node3D
var slab:ShaderMaterial
var limestone:ShaderMaterial
var soaked:ShaderMaterial
var lawn:ShaderMaterial
var steel:StandardMaterial3D
var old_quay:ShaderMaterial
var apron:Array
var apron_top:MeshInstance3D
var apron_old:MeshInstance3D
var host:Node3D
func setup(decor:Node3D)->void:
 host=decor
 slab=grain(Color("aea996"),Color("d0c9b9"),false)
 limestone=grain(Color("6d6658"),Color("b6a489"),true)
 soaked=grain(Color("3a3d33"),Color("6f6b55"),true)
 lawn=grain(Color("586844"),Color("81904f"),false)
 steel=host.flat("424948",.69,.29)
 old_quay=grain(Color("8c7966"),Color("ada089"),false)
 detail=Node3D.new(); detail.name="Paseo_actual"; add_child(detail)
 period_detail=Node3D.new();period_detail.name="Embarcadero_historico";add_child(period_detail)
 shore=rounded(shore,.21)
 inner=rounded(inner,.16)
 apron=[Vector2(3,19.8),Vector2(18,15.0),Vector2(29,12.8),Vector2(55,12.7),Vector2(86,12.7),Vector2(112,12.6),Vector2(124.0,12.4),Vector2(128.1,10.6),Vector2(132.9,8.32)]
 var shore_rev:=shore.duplicate();shore_rev.reverse();apron.append_array(shore_rev)
 apron_top=deck(apron,slab,false,self)
 apron_old=deck(apron,old_quay,false,self)
 var opposite:Array=inner.duplicate()
 opposite.append_array([Vector2(189.7,-19.2),Vector2(159,-20.0),Vector2(139,-21.0),Vector2(133.7,-19.0),Vector2(130.7,-8.9)])
 deck(opposite,slab,true,detail)
 deck(opposite,old_quay,true,period_detail)
 wall(shore,3.8,3.68,self,false)
 wall(inner,3.8,3.70,self,false)
 # Low approaches on either side of the live channel: stepped stone sills, not a bridge.
 for side:float in [-1.,1.]:
  var edge:Array=[Vector2(120.5,side*8.15),Vector2(131.9,side*8.15),Vector2(133.4,side*9.25),Vector2(135.3,side*12.4)]
  if side<0:edge.reverse()
  wall(edge,3.94,3.94,period_detail,true)
  var seatx:=131.6
  host.box(Vector3(seatx,1.76,side*8.08),Vector3(2.95,3.62,.77),limestone,period_detail)
  host.box(Vector3(seatx,3.58,side*8.08),Vector3(3.04,.17,.87),slab,period_detail)
  host.box(Vector3(seatx-.26,2.02,side*7.57),Vector3(.66,3.12,.19),host.tar,period_detail)
 var joints:Array=[]
 for k in range(6):
  var x:=14.5+k*20.7
  var top:=deck_height(Vector2(x,25),false)+.055
  raised_strip(x,x+15.6,24.0,26.9,top,detail)
  for dz in [-1.6,2.7]:bollard(Vector3(x+19,top-.05,26.0+dz),detail)
 for index:int in range(10):
  var x:=9.3+index*12.8
  var y:=deck_height(Vector2(x,31.0),false)
  var lamp:StandardMaterial3D=host.flat("4f5d5c",.56,.23)
  var lens:StandardMaterial3D=host.flat("d9dfcf",.46,.01)
  var base:=Vector3(x,y,31.0)
  var end:=base+Vector3(.1,3.45,.25)
  host.pipe(base,end,.052,lamp,detail,8)
  host.box(end+Vector3(.0,.018,.18),Vector3(.14,.12,.54),lamp,detail)
  host.box(end+Vector3(.0,-.056,.18),Vector3(.103,.026,.45),lens,detail)
 # Fine joint between the pale dock edge and the drive; keeps modern asphalt in place.
 for x in range(18,126,10):
  var z:=-15.1+.018*(x-55)
  bollard(Vector3(x,4.27-(x-18)*.0028,z),detail)
 for xy:Vector2 in [Vector2(24,12.8),Vector2(68,13.05),Vector2(110,13.55),Vector2(116,-11.9)]:
  var y:=4.3-xy.x*.0024
  host.box(Vector3(xy.x,y+.265,xy.y),Vector3(1.55,.102,.47),host.wood,detail)
  for k in [-.57,.57]:host.box(Vector3(xy.x+k,y+.115,xy.y),Vector3(.12,.26,.44),steel,detail)
 # Steel rubbing bands and flanking bollards exist outside the swept path.
 for p:Vector2 in [Vector2(128.6,9.8),Vector2(132.8,10.7),Vector2(127.0,-9.9),Vector2(132.2,-10.8)]:
  bollard(Vector3(p.x,3.92,p.y),period_detail)
func era(use:bool)->void:
 detail.visible=not use
 period_detail.visible=use
 apron_top.visible=not use
 apron_old.visible=use
func _strip_mask(a:Vector2,b:Vector2,amount:float,ymin:float)->Array:
 # Inland is to the left along both traced chains except the southern chain.
 var d:=(b-a).normalized(); var r:=Vector2(-d.y,d.x)*amount
 var pts: Array=[a,b,b+r,a+r]
 if amount<0:pts.reverse()
 return [pts,ymin]
func common_masks()->Array:
 var cuts:Array=[]
 # remove stray parts of the native sand / pedestrian edge on the water side
 for i in range(shore.size()-1):
  cuts.append(_strip_mask(shore[i],shore[i+1],8.4,-.2))
 # Remove only the high native patches that poke through the authored apron;
 # low substrate hidden underneath can remain intact.
 var ii:=Geometry2D.triangulate_polygon(PackedVector2Array(apron))
 for j in range(0,ii.size(),3):
  var tri:Array=[apron[ii[j]],apron[ii[j+1]],apron[ii[j+2]]]
  if (tri[1]-tri[0]).cross(tri[2]-tri[0])<0:tri.reverse()
  cuts.append([tri,3.51])
 # north path runs in the opposite sense; here the sea is also on its left
 for i in range(inner.size()-1):
  cuts.append(_strip_mask(inner[i],inner[i+1],9.0,-.3))
 # Clear long stray strips in the slip and in the run-up to the caisson.
 cuts.append([[Vector2(9,36.25),Vector2(84,36.1),Vector2(121,37.2),Vector2(135,37.3),Vector2(135,47.8),Vector2(9,43.0)],-.40])
 cuts.append([[Vector2(133.7,-8.08),Vector2(147.8,-14.97),Vector2(168.,-14.55),Vector2(168.,14.9),Vector2(136.5,14.9),Vector2(133.7,8.08)],-.30])
 cuts.append([[Vector2(161.1,14.45),Vector2(174.0,14.40),Vector2(174.0,40.0),Vector2(158.4,38.5),Vector2(162.4,23.4)],-.40])
 return cuts
func period_masks()->Array:
 return [[[Vector2(126.8,-7.82),Vector2(161,-7.82),Vector2(161,7.82),Vector2(126.8,7.82)],.3]]
func rounded(p:Array,f:float)->Array:
 var q:Array=[p[0]]
 for i in range(1,p.size()-1):
  var a:Vector2=p[i-1];var b:Vector2=p[i];var c:Vector2=p[i+1]
  var k:=minf(minf(a.distance_to(b),c.distance_to(b))*f,1.9)
  var l:=b+(a-b).normalized()*k;var r:=b+(c-b).normalized()*k
  for j in range(5):
   var u:=j/4.0; q.append(l.lerp(b,u).lerp(b.lerp(r,u),u))
 q.append(p[-1]); return q
func deck_height(p:Vector2,north:bool)->float:
 if north: return lerpf(3.8,3.67,smoothstep(130.,199.,p.x))
 var shoulder:=lerpf(4.10,3.78,clampf((p.x-18)/145.,0.,1.))
 return lerpf(shoulder,lerpf(3.81,3.68,p.x/165.),smoothstep(22.,30.,p.y))
func deck(poly:Array,material:Material,north:bool,parent:Node3D)->MeshInstance3D:
 var idx:=Geometry2D.triangulate_polygon(PackedVector2Array(poly))
 var st:=SurfaceTool.new();st.begin(Mesh.PRIMITIVE_TRIANGLES)
 for j in range(0,idx.size(),3):
  for k in [0,1,2]:
   var p:Vector2=poly[idx[j+k]];st.set_uv(p);st.set_normal(Vector3.UP);st.add_vertex(at(p,deck_height(p,north)))
 var result:MeshInstance3D=host.put(st.commit(),Vector3.ZERO,Vector3.ONE,material,parent)
 result.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
 return result
func wall(pts:Array,lo:float,hi:float,parent:Node3D,low_wall:bool)->void:
 var run:=0.
 var wet:=SurfaceTool.new();wet.begin(Mesh.PRIMITIVE_TRIANGLES)
 var face:=SurfaceTool.new();face.begin(Mesh.PRIMITIVE_TRIANGLES)
 var top:=SurfaceTool.new();top.begin(Mesh.PRIMITIVE_TRIANGLES)
 for i in range(pts.size()-1):
  var a:Vector2=pts[i];var b:Vector2=pts[i+1]
  var d:=(b-a).normalized();var inward:=Vector2(d.y,-d.x)*.74
  var ya:=lerpf(lo,hi,clampf(a.x/165.,0.,1.));var yb:=lerpf(lo,hi,clampf(b.x/165.,0.,1.))
  if not low_wall:
   var north:bool=pts==inner
   ya=deck_height(a,north)-.025; yb=deck_height(b,north)-.025
  var toe:=2.15 if low_wall else 1.40
  quad(wet,at(a,-.35),at(b,-.35),at(b,toe),at(a,toe),run,run+a.distance_to(b))
  quad(face,at(a,toe),at(b,toe),at(b,yb),at(a,ya),run,run+a.distance_to(b))
  quad(top,at(a,ya),at(b,yb),at(b+inward,yb+.018),at(a+inward,ya+.018),run,run+a.distance_to(b))
  run+=a.distance_to(b)
 for pair in [[wet,soaked],[face,limestone],[top,slab]]:
  var s:SurfaceTool=pair[0];s.generate_normals();host.put(s.commit(),Vector3.ZERO,Vector3.ONE,pair[1],parent)
func at(p:Vector2,y:float)->Vector3:return Vector3(p.x,y,p.y)
func quad(s:SurfaceTool,a:Vector3,b:Vector3,c:Vector3,d:Vector3,low:float,high:float)->void:
 var height:=maxf(.04,a.distance_to(d))
 var v:Array=[a,b,c,a,c,d];var u:Array=[Vector2(low,0),Vector2(high,0),Vector2(high,height),Vector2(low,0),Vector2(high,height),Vector2(low,height)]
 for i in range(6):s.set_uv(u[i]);s.add_vertex(v[i])
func raised_strip(x0:float,x1:float,z0:float,z1:float,y:float,par:Node3D)->void:
 host.box(Vector3((x0+x1)*.5,y-.08,(z0+z1)*.5),Vector3(x1-x0,.17,z1-z0),limestone,par)
 host.box(Vector3((x0+x1)*.5,y+.02,(z0+z1)*.5),Vector3(x1-x0-.27,.06,z1-z0-.27),lawn,par)
func bollard(p:Vector3,par:Node3D)->void:
 host.pipe(p,p+Vector3.UP*.55,.115,steel,par,8)
 host.pipe(p+Vector3.UP*.48,p+Vector3.UP*.57,.136,steel,par,8)
func grain(a:Color,b:Color,wall_texture:bool)->ShaderMaterial:
 var sh:=Shader.new();sh.code="""shader_type spatial;
 render_mode cull_disabled;
 uniform vec4 a:source_color;
 uniform vec4 b:source_color;
 uniform bool wall_texture;
 varying vec3 wp;
 float hash(vec2 q){return fract(sin(dot(q,vec2(167.01,107.4)))*19411.3);}
 void vertex(){wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
 void fragment(){
 vec2 p=wall_texture?vec2(UV.x*1.18,wp.y*4.0):wp.xz*1.18;
 float row=floor(p.y);p.x+=mod(row,2.)*.5;
 vec2 f=fract(p);
 float seam=smoothstep(.011,.028,min(min(f.x,1.-f.x),min(f.y,1.-f.y)));
 float wear=hash(floor(p))*0.37+hash(floor(p*vec2(45.,69.)))*0.23+0.23;
 ALBEDO=mix(a.rgb,b.rgb,wear)*(0.74+0.26*seam);
 ROUGHNESS=.94;
 }
 """;var m:=ShaderMaterial.new();m.shader=sh;m.set_shader_parameter("a",a);m.set_shader_parameter("b",b);m.set_shader_parameter("wall_texture",wall_texture);return m
