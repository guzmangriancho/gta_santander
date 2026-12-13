class_name TerrainCanopy
extends RefCounted
## Chunk-local batches for terrain-supported canopy, not an inventory of trunks.
const VERSION_MAGIC := 0x56415447 # GTAV, little-endian
const ROW_BYTES := 24
const VARIANTS := 4
const UPPER_SPAN := 4380.0
static var _meshes: Array[ArrayMesh] = []
static var _leaf_material: StandardMaterial3D

static func _begin() -> SurfaceTool:
	if _leaf_material == null:
		_leaf_material = StandardMaterial3D.new()
		_leaf_material.vertex_color_use_as_albedo = true
		_leaf_material.vertex_color_is_srgb = true
		_leaf_material.roughness = 0.94
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_material(_leaf_material)
	return tool

static func _face(t: SurfaceTool,a: Vector3,b: Vector3,c: Vector3, outward: Vector3,tint: Color) -> void:
	# Godot's front side has clockwise winding.
	var n := (c-a).cross(b-a).normalized()
	if n.dot(outward) < 0.0:
		var temp := b
		b = c
		c = temp
		n = -n
	t.set_normal(n)
	t.set_color(tint)
	t.add_vertex(a)
	t.add_vertex(b)
	t.add_vertex(c)

static func _lobe(t: SurfaceTool, center: Vector3, span: Vector3, tint: Color, angle: float) -> void:
	const RIM := 7
	var rows: Array[PackedVector3Array] = []
	for ring in range(3):
		var r := PackedVector3Array()
		var slope := (float(ring)-1.0)*0.58
		for i in range(RIM):
			var th := TAU*float(i)/float(RIM)+angle+0.21*float(ring)
			var rng := 0.91+0.08*sin(float(i)*16.7+angle*10.+float(ring))
			var radius := sqrt(1.0-slope*slope)*rng
			r.append(center+Vector3(cos(th)*span.x*radius,span.y*(slope+.06*sin(th*7.1)),sin(th)*span.z*radius))
		rows.append(r)
	for i in range(RIM):
		var j := (i+1)%RIM
		var shade := tint.darkened(0.16+0.05*cos(float(i)*13.+angle))
		var r0 := rows[0]
		var r2 := rows[2]
		var p := center - Vector3.UP*span.y*.91
		_face(t,r0[i],r0[j],p,(r0[i]+r0[j]+p)/3.-center,shade)
		for ring in range(2):
			var r := rows[ring]
			var s := rows[ring+1]
			shade=tint.lightened(.02*float(ring)+.05*sin(i*7.8+angle))
			_face(t,r[i],r[j],s[i],(r[i]+r[j]+s[i])/3.-center,shade)
			_face(t,r[j],s[j],s[i],(r[j]+s[j]+s[i])/3.-center,shade.darkened(.015))
		var q := center+Vector3.UP*span.y
		_face(t,r2[i],r2[j],q,(r2[i]+r2[j]+q)/3.-center,tint.lightened(.065))

static func _mesh(kind: int) -> ArrayMesh:
	while _meshes.size() <= kind:
		_meshes.append(null)
	if _meshes[kind] != null:
		return _meshes[kind]
	var t := _begin()
	var shades := [Color("526d3d"),Color("46613b"),Color("597746"),Color("394f33")]
	var foliage: Color = shades[kind]
	var root := Vector3(0.,-.04,0.)
	var top := Vector3(.03,.72,-.026)
	for i in range(6):
		var a := TAU*i/6.
		var b := TAU*(i+1)/6.
		var k := Vector3(cos(a),0.,sin(a))
		var l := Vector3(cos(b),0.,sin(b))
		var tint := Color("655649").darkened(.08+.09*sin(i*8.3))
		_face(t,root+k*.065,root+l*.065,top+k*.024,k+l,tint)
		_face(t,top+k*.024,root+l*.065,top+l*.024,k+l,tint)
	var narrow := 0.77 if kind==3 else 1.
	_lobe(t,Vector3(.019,.76,.065),Vector3(.61*narrow,.253,.55*narrow),foliage,kind*.73)
	for i in range(4):
		var th := TAU*float(i)/4.+kind*.87
		var rise := .60+.065*sin(i*8.71+kind*5.)
		var c := Vector3(cos(th)*.43*narrow,rise,sin(th)*.39*narrow)
		var s := Vector3(.50*narrow+.05*cos(i*7.),.231+.026*sin(i*5.7),.48*narrow)
		_lobe(t,c,s,foliage.darkened(.045+.07*sin(i*5.+kind)),th)
	var mesh := t.commit()
	_meshes[kind]=mesh
	return mesh

static func attach(chunk: Node3D, path: String) -> Node3D:
	if not FileAccess.file_exists(path):
		return null
	var f := FileAccess.open(path,FileAccess.READ)
	if f == null or f.get_length()<8 or f.get_32() != VERSION_MAGIC:
		return null
	var count := f.get_32()
	if count <= 0 or count > 1200 or 8+ROW_BYTES*count != f.get_length():
		return null
	var entries: Array[Array] = [[],[],[],[]]
	var mid_heights: Array[PackedFloat32Array] = [PackedFloat32Array(),PackedFloat32Array(),PackedFloat32Array(),PackedFloat32Array()]
	for i in range(count):
		var x:=f.get_float()
		var y:=f.get_float()
		var z:=f.get_float()
		var h:=f.get_float()
		var density:=f.get_float()
		var y_mid:=f.get_float()
		if not is_finite(x+y+z+h+density+y_mid) or absf(x)>250. or absf(z)>250. or y<2.5 or y_mid<2.5 or absf(y_mid-y)>.67 or h<4. or h>27.:
			continue
		var seed_value := absi(hash(Vector2i(roundi(chunk.position.x+x),roundi(chunk.position.z+z))))
		var type := seed_value % VARIANTS
		var angle := TAU*float(seed_value%997)/997.
		var width := clampf(0.9+h*.25+density*1.15,1.9,5.7) * (0.86+0.29*float(seed_value%347)/347.)
		var radius_z := width*(0.83+0.28*float(seed_value%113)/113.)
		var scale := Basis(Vector3.UP,angle).scaled_local(Vector3(width,h,radius_z))
		entries[type].append(Transform3D(scale,Vector3(x,y,z)))
		mid_heights[type].append(y_mid)
	var group := Node3D.new()
	group.name="CanopyFromTerrainData"
	for type in range(VARIANTS):
		if entries[type].is_empty():
			continue
		var m := MultiMesh.new()
		m.transform_format=MultiMesh.TRANSFORM_3D
		m.mesh=_mesh(type)
		m.instance_count=entries[type].size()
		for i in range(m.instance_count):
			m.set_instance_transform(i,entries[type][i])
		var child := MultiMeshInstance3D.new()
		child.name="CanopyShape%d" % type
		child.multimesh=m
		child.set_meta("near_transforms",entries[type])
		child.set_meta("mid_heights",mid_heights[type])
		child.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
		child.visibility_range_end=UPPER_SPAN
		child.visibility_range_end_margin=250.
		group.add_child(child)
	chunk.add_child(group)
	return group
