extends Node3D
## Cadastral landmark streamed with c_30_15. High-detail seats use a MultiMesh.
## Asset paths are referenced directly by the project, not through the zone index.

const MODEL := preload("res://landmarks/el_sardinero/estadio.glb")
const COLLIDER := preload("res://landmarks/el_sardinero/colision.glb")
const BASE := "res://landmarks/el_sardinero/"
const CHUNK_ID := "c_30_15"
const PITCH_ENTRY := Vector3(636.67, 8.20, -1568.86)
const PITCH_HEADING := Vector2(0.93238, -0.36147)

var _is_near: bool = true
var _seats: MultiMeshInstance3D
var _physics: StaticBody3D

func _ready() -> void:
	var config: Variant = WorldDataLoader.load_json(BASE + "origen.json")
	if not config is Dictionary:
		push_error("Sardinero: origen catastral no encontrado")
		return
	var origin: Array = config["origen_local_xz"]
	position = Vector3(float(origin[0]), 0.0, float(origin[1]))
	rotation_degrees.y = float(config["giro_y_grados"])
	var model_root: Node = MODEL.instantiate()
	add_child(model_root)
	_disable_gi_recursive(model_root)
	_make_seats()


func _disable_gi_recursive(root_node: Node) -> void:
	if root_node is GeometryInstance3D:
		(root_node as GeometryInstance3D).gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	for child in root_node.get_children():
		_disable_gi_recursive(child)

func set_near(is_near: bool) -> void:
	_is_near = is_near
	if is_instance_valid(_seats):
		_seats.visible = is_near

func set_physics_active(enabled: bool) -> void:
	if enabled == is_instance_valid(_physics):
		return
	if not enabled:
		remove_child(_physics)
		_physics.queue_free()
		_physics = null
		return
	var source: Node3D = COLLIDER.instantiate()
	var instances := source.find_children("*", "MeshInstance3D", true, false)
	var mesh_node: MeshInstance3D = source as MeshInstance3D
	if mesh_node == null and not instances.is_empty():
		mesh_node = instances[0] as MeshInstance3D
	if mesh_node == null or mesh_node.mesh == null:
		source.free()
		push_error("Sardinero: malla de colisión no encontrada")
		return
	var shape := CollisionShape3D.new()
	shape.shape = mesh_node.mesh.create_trimesh_shape()
	var leaf_shape := shape.shape as ConcavePolygonShape3D
	if leaf_shape != null:
		leaf_shape.backface_collision = true
	source.free()
	_physics = StaticBody3D.new()
	_physics.name = "ColElSardinero"
	_physics.collision_layer = 1 | 4
	_physics.collision_mask = 0
	_physics.add_child(shape)
	add_child(_physics)

func _seat_mesh() -> ArrayMesh:
	# A folded seat pan and angled back. 16 triangles, to keep the whole stand cheap.
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var base := [Vector3(-.194,.17,-.17),Vector3(.194,.17,-.17),Vector3(.201,.16,.13),Vector3(-.201,.16,.13)]
	var bottom := [Vector3(-.165,.11,-.158),Vector3(.165,.11,-.158),Vector3(.17,.104,.11),Vector3(-.17,.104,.11)]
	_seat_quad(tool, base[0],base[1],base[2],base[3],Vector3.UP)
	for i in range(4):
		var j := (i+1)%4
		var norm: Vector3 = (base[i]+base[j])*.5
		norm.y = 0
		_seat_quad(tool,base[i],base[j],bottom[j],bottom[i],norm.normalized())
	var a := Vector3(-.189,.16,-.171)
	var b := Vector3(.189,.16,-.171)
	var c := Vector3(.198,.42,-.226)
	var d := Vector3(-.198,.42,-.226)
	_seat_quad(tool, a,b,c,d,Vector3(0,.19,.98).normalized())
	_seat_quad(tool, a,b,c,d,Vector3(0,-.19,-.98).normalized())
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.58
	tool.set_material(mat)
	return tool.commit()

func _seat_quad(tool: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, normal: Vector3) -> void:
	var verts: Array[Vector3] = [a,b,c,a,c,d]
	if (b-a).cross(c-a).dot(normal) > 0:
		verts = [a,c,b,a,d,c]
	for vert in verts:
		tool.set_normal(normal)
		tool.set_color(Color.WHITE)
		tool.add_vertex(vert)

func _make_seats() -> void:
	var file := FileAccess.open(BASE + "butacas.bin",FileAccess.READ)
	if file == null:
		push_error("Sardinero: no se encontraron las butacas")
		return
	var count := int(file.get_32())
	if count <= 0 or count > 30000 or file.get_length() != 4 + 28 * count:
		push_error("Sardinero: archivo de butacas inválido")
		return
	var rows := file.get_buffer(28*count).to_float32_array()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = _seat_mesh()
	mm.instance_count = count
	for i in range(count):
		var n := i*7
		mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, rows[n+3]),Vector3(rows[n],rows[n+1],rows[n+2])))
		mm.set_instance_color(i, Color(rows[n+4],rows[n+5],rows[n+6],1.0))
	_seats = MultiMeshInstance3D.new()
	_seats.name = "Butacas"
	_seats.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_seats.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_seats.visibility_range_end = 420.0
	_seats.multimesh = mm
	_seats.visible = _is_near
	add_child(_seats)
