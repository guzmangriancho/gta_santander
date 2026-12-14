extends Node3D
## Authored dry dune vegetation on the native terrain. No collision or ground plane.
const DATA := "res://pilot_coastal_materials/puntal-dry-grass.bin"
const MATERIAL := """shader_type spatial;
render_mode cull_disabled, unshaded;
varying vec4 tone;
void vertex() {
	tone=COLOR;
	vec3 p=MODEL_MATRIX[3].xyz;
	VERTEX.x+=sin(TIME*1.65+p.x*.06+p.z*.08)*.071*UV.y*UV.y;
}
void fragment() {
	ALBEDO=mix(vec3(.34,.29,.17),vec3(.76,.65,.42),UV.y)*tone.r;
	ROUGHNESS=.98;
}
"""

func build() -> void:
	var file := FileAccess.open(DATA, FileAccess.READ)
	if file == null or file.get_buffer(4).get_string_from_ascii() != "PGRA":
		return
	var mesh := _make_blades()
	for i in range(file.get_32()):
		var n := file.get_32()
		var raw := file.get_buffer(n * 24).to_float32_array()
		if n == 0 or raw.size() != n * 6:
			return
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_colors = true
		batch.mesh = mesh
		batch.instance_count = n
		var anchor := Vector3(raw[0], 0., raw[2])
		for j in range(n):
			var k := j * 6
			var scale := raw[k + 3]
			var basis := Basis(Vector3.UP,raw[k+4]).scaled_local(Vector3(scale*.90,scale,scale*.90))
			var pos := Vector3(raw[k],raw[k+1],raw[k+2])-anchor
			batch.set_instance_transform(j,Transform3D(basis,pos))
			batch.set_instance_color(j,Color(raw[k+5],1.,1.))
		var node := MultiMeshInstance3D.new()
		node.multimesh = batch
		node.position = anchor
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.visibility_range_end = 300.
		node.visibility_range_end_margin = 35.0
		node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(node)

func _make_blades() -> ArrayMesh:
	var painter := SurfaceTool.new()
	painter.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(11):
		var a := TAU*float(i)/11.
		var along := Vector3(cos(a),0.,sin(a))
		var across := Vector3(-sin(a),0.,cos(a))
		var bottom := along*(.04+float(i%3)*.025)
		var joint := along*(.14+float(i%3)*.04)+Vector3.UP*(.41+float(i%4)*.055)
		var tip := along*(.33+float(i%3)*.06)+Vector3.UP*(.69+float(i%4)*.075)
		var row := [bottom-across*.025,bottom+across*.025,joint+across*.017,
			bottom-across*.025,joint+across*.017,joint-across*.017,
			joint-across*.017,joint+across*.017,tip]
		var uv_height := [0.,0.,.58,0.,.58,.58,.58,.58,1.]
		for k in range(row.size()):
			painter.set_uv(Vector2(0.,uv_height[k]))
			painter.add_vertex(row[k])
	painter.generate_normals()
	var shader := Shader.new()
	shader.code = MATERIAL
	var material := ShaderMaterial.new()
	material.shader = shader
	painter.set_material(material)
	return painter.commit()
