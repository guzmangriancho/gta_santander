class_name SkidmarkSystem
extends Node3D

## Pooled world-space tire skidmark renderer for drifting and hard braking.

const MAX_QUADS := 900
const MIN_STEP_M := 0.35
const MAX_STEP_M := 4.5
const HALF_WIDTH_M := 0.12

var _mesh_instance: MeshInstance3D
var _imm: ImmediateMesh
var _mat: StandardMaterial3D

var _quads: Array[Dictionary] = []
var _has_prev: Array[bool] = [false, false, false, false]
var _prev_pos: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _prev_left: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _prev_right: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var _dirty: bool = false


func _ready() -> void:
	_imm = ImmediateMesh.new()
	_mat = StandardMaterial3D.new()
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.vertex_color_use_as_albedo = true
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	_mesh_instance = MeshInstance3D.new()
	_mesh_instance.name = "SkidmarksMesh"
	_mesh_instance.mesh = _imm
	_mesh_instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_mesh_instance.extra_cull_margin = 25000.0
	add_child(_mesh_instance)


func add_wheel_mark(
	wheel_idx: int,
	contact_pos: Vector3,
	normal: Vector3,
	right_dir: Vector3,
	intensity: float,
) -> void:
	if wheel_idx < 0 or wheel_idx >= 4:
		return

	var nrm := normal.normalized() if normal.length_squared() > 0.001 else Vector3.UP
	var c := contact_pos + nrm * 0.035
	var r_vec := right_dir - nrm * right_dir.dot(nrm)
	if r_vec.length_squared() < 0.0001:
		r_vec = Vector3.RIGHT
	else:
		r_vec = r_vec.normalized()

	var cur_left := c - r_vec * HALF_WIDTH_M
	var cur_right := c + r_vec * HALF_WIDTH_M

	if not _has_prev[wheel_idx]:
		_has_prev[wheel_idx] = true
		_prev_pos[wheel_idx] = c
		_prev_left[wheel_idx] = cur_left
		_prev_right[wheel_idx] = cur_right
		return

	var dist := c.distance_to(_prev_pos[wheel_idx])
	if dist > MAX_STEP_M:
		_prev_pos[wheel_idx] = c
		_prev_left[wheel_idx] = cur_left
		_prev_right[wheel_idx] = cur_right
		return
	if dist < MIN_STEP_M:
		return

	var alpha := clampf(intensity, 0.14, 0.72)
	if _quads.size() >= MAX_QUADS:
		_quads.pop_front()
	_quads.append({
		"p0": _prev_left[wheel_idx],
		"p1": _prev_right[wheel_idx],
		"p2": cur_right,
		"p3": cur_left,
		"alpha": alpha,
	})

	_prev_pos[wheel_idx] = c
	_prev_left[wheel_idx] = cur_left
	_prev_right[wheel_idx] = cur_right
	_dirty = true


func break_wheel_trail(wheel_idx: int) -> void:
	if wheel_idx >= 0 and wheel_idx < 4:
		_has_prev[wheel_idx] = false


func clear_all() -> void:
	_quads.clear()
	for i in range(4):
		_has_prev[i] = false
	_dirty = true


func _process(_delta: float) -> void:
	if not _dirty or _imm == null:
		return
	_dirty = false
	_imm.clear_surfaces()
	if _quads.is_empty():
		return

	_imm.surface_begin(Mesh.PRIMITIVE_TRIANGLES, _mat)
	for q in _quads:
		var col := Color(0.06, 0.06, 0.07, float(q["alpha"]))
		var p0: Vector3 = q["p0"]
		var p1: Vector3 = q["p1"]
		var p2: Vector3 = q["p2"]
		var p3: Vector3 = q["p3"]

		_imm.surface_set_normal(Vector3.UP)
		_imm.surface_set_color(col)
		_imm.surface_add_vertex(p0)
		_imm.surface_add_vertex(p1)
		_imm.surface_add_vertex(p2)

		_imm.surface_set_normal(Vector3.UP)
		_imm.surface_set_color(col)
		_imm.surface_add_vertex(p0)
		_imm.surface_add_vertex(p2)
		_imm.surface_add_vertex(p3)
	_imm.surface_end()
