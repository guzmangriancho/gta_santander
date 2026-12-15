class_name GameMap
extends CanvasLayer

## GTA-style minimap (bottom-left, rotates with the camera) and full-screen map [M].
## Full map: wheel = zoom, left drag = pan, right click = teleport. Detail (streets,
## buildings, labels, POIs) appears progressively with zoom.
## Static geometry is drawn once into cached canvas items inside a SubViewport;
## pan/zoom only changes the viewport canvas transform (GPU-side, very cheap).

signal open_changed(is_open: bool)

signal teleport_requested(world_xz: Vector2)

const TILE := 1000.0
const CELL := 500.0
const BAND_STEP := 1.5
const LAYER_CLASSES: Array = [[5], [4], [3], [2], [0, 1]]  # bottom -> top
const LAYER_MAX_MPP: Array[float] = [1.6, 3.4, 9.0, 32.0, 1e9]
const ROAD_COL: Array[Color] = [
	Color(0.98, 0.74, 0.33), Color(0.94, 0.95, 0.97), Color(0.80, 0.82, 0.86),
	Color(0.57, 0.60, 0.65), Color(0.44, 0.47, 0.52), Color(0.40, 0.48, 0.42),
]
const ROAD_PX: Array[float] = [3.0, 2.6, 2.0, 1.5, 1.1, 1.0]
const ROAD_M: Array[float] = [14.0, 12.0, 9.0, 7.0, 4.5, 2.5]
const STREET_LABEL_MAX_MPP: Array[float] = [5.0, 5.0, 3.0, 1.5, 0.75, 0.6]
const BUILDING_MAX_MPP := 2.4
const BUILDING_COL := Color(0.29, 0.32, 0.37)
const SEA_COL := Color(0.08, 0.16, 0.24)
const PLACE_MAX_MPP: Array[float] = [80.0, 18.0, 6.5, 2.6]
const POI_MAX_MPP: Array[float] = [14.0, 4.5, 1.9, 0.8]
const POI_COL := {
	"landmark": Color(1.0, 0.80, 0.30), "culture": Color(0.80, 0.55, 0.95),
	"beach": Color(0.98, 0.86, 0.55), "park": Color(0.45, 0.82, 0.48),
	"sport": Color(0.40, 0.75, 0.95), "hotel": Color(0.55, 0.65, 1.0),
	"food": Color(1.0, 0.58, 0.35), "health": Color(1.0, 0.40, 0.42),
	"fuel": Color(0.95, 0.85, 0.30), "edu": Color(0.65, 0.75, 0.85),
	"service": Color(0.70, 0.78, 0.86), "transport": Color(0.35, 0.80, 0.90),
	"shop": Color(0.90, 0.60, 0.80),
}
const MINI_SIZE := Vector2(300.0, 190.0)
const MINI_MARGIN := Vector2(22.0, 22.0)
const FULL_MIN_MPP := 0.25
const FULL_MAX_MPP := 40.0

var _frame: Panel
var _frame_style: StyleBoxFlat
var _vp: SubViewport
var _world: Node2D
var _overlay: Control
var _font: Font

var _layers: Array[Node2D] = []  # road layers by LAYER_CLASSES index
var _road_tiles: Array = []  # per layer: Dictionary[Vector2i -> RoadTile]
var _bld_layer: Node2D
var _labels: Array = []  # Dictionary entries
var _label_grid: Dictionary = {}  # Vector2i -> PackedInt32Array
var _load_task: int = -1
var _loaded: Dictionary = {}
var _ready_data := false

var _open := false
var _prev_mouse_mode := Input.MOUSE_MODE_VISIBLE
var _center := Vector2.ZERO
var _mpp := 1.6
var _target_mpp := 3.0
var _rot := 0.0
var _band := -999
var _dragging := false
var _zoom_anchor := Vector2(-1, -1)

var _player_pos := Vector2.ZERO
var _player_fwd := Vector2(0, -1)
var _player_cam_fwd := Vector2(0, -1)
var _mini_mpp := 1.6
var _street := ""
var _xform := Transform2D.IDENTITY


class RoadTile extends Node2D:
	var roads: Array = []  # [cls, PackedVector2Array]
	var width_mpp := -1.0

	func _draw() -> void:
		for r in roads:
			var cls: int = r[0]
			var w := maxf(GameMap.ROAD_M[cls], GameMap.ROAD_PX[cls] * width_mpp)
			draw_polyline(r[1], GameMap.ROAD_COL[cls], w, false)


class MeshTile extends Node2D:
	var mesh: ArrayMesh
	var color := Color.WHITE

	func _draw() -> void:
		if mesh != null:
			draw_mesh(mesh, null, Transform2D.IDENTITY, color)


class SeaBg extends Node2D:
	func _draw() -> void:
		draw_rect(Rect2(-60000, -60000, 120000, 120000), GameMap.SEA_COL)


func _ready() -> void:
	layer = 5
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font = ThemeDB.fallback_font
	_build_ui()
	_set_open(false)
	var dir := WorldDataLoader.resolve_repo_path("data/processed/world/map")
	_load_task = WorkerThreadPool.add_task(_load_data.bind(dir), false, "map_load")


func _exit_tree() -> void:
	if _load_task >= 0:
		WorkerThreadPool.wait_for_task_completion(_load_task)
		_load_task = -1


func is_loaded() -> bool:
	return _ready_data


func is_open() -> bool:
	return _open


## Called every frame by WorldRoot.
func update_player(pos: Vector3, body_fwd: Vector3, cam_fwd: Vector3, speed_kmh: float, street: String) -> void:
	_player_pos = Vector2(pos.x, pos.z)
	var bf := Vector2(body_fwd.x, body_fwd.z)
	if bf.length_squared() > 1e-4:
		_player_fwd = bf.normalized()
	var cf := Vector2(cam_fwd.x, cam_fwd.z)
	if cf.length_squared() > 1e-4:
		_player_cam_fwd = cf.normalized()
	_street = street
	var target := lerpf(1.1, 2.8, clampf(speed_kmh / 120.0, 0.0, 1.0))
	target *= clampf(1.0 + (pos.y - 40.0) / 120.0, 1.0, 6.0)
	_mini_mpp = lerpf(_mini_mpp, target, 0.04)


# ---------------------------------------------------------------- UI

func _build_ui() -> void:
	_frame = Panel.new()
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.clip_children = CanvasItem.CLIP_CHILDREN_AND_DRAW
	_frame_style = StyleBoxFlat.new()
	_frame_style.bg_color = SEA_COL
	_frame.add_theme_stylebox_override("panel", _frame_style)
	add_child(_frame)

	var svc := SubViewportContainer.new()
	svc.stretch = true
	svc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	svc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_frame.add_child(svc)

	_vp = SubViewport.new()
	_vp.disable_3d = true
	_vp.transparent_bg = false
	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		_vp.msaa_2d = Viewport.MSAA_4X
	_vp.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	svc.add_child(_vp)

	_world = Node2D.new()
	_vp.add_child(_world)
	_world.add_child(SeaBg.new())

	_overlay = Control.new()
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.draw.connect(_draw_overlay)
	_overlay.gui_input.connect(_on_overlay_input)
	_frame.add_child(_overlay)


func _set_open(open: bool) -> void:
	var was_open := _open
	_open = open
	if open:
		_frame_style.corner_radius_top_left = 0
		_frame_style.corner_radius_top_right = 0
		_frame_style.corner_radius_bottom_left = 0
		_frame_style.corner_radius_bottom_right = 0
		_frame_style.set_border_width_all(0)
		_frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
		_center = _player_pos
		_mpp = maxf(_mini_mpp * 1.6, 2.0)
		_target_mpp = 3.0
		_rot = 0.0
		_prev_mouse_mode = Input.mouse_mode
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_tree().paused = true
	else:
		_frame_style.set_corner_radius_all(12)
		_frame_style.set_border_width_all(2)
		_frame_style.border_color = Color(1, 1, 1, 0.16)
		_frame_style.shadow_color = Color(0, 0, 0, 0.35)
		_frame_style.shadow_size = 6
		_frame.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
		_frame.offset_left = MINI_MARGIN.x
		_frame.offset_right = MINI_MARGIN.x + MINI_SIZE.x
		_frame.offset_top = -MINI_MARGIN.y - MINI_SIZE.y
		_frame.offset_bottom = -MINI_MARGIN.y
		_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_dragging = false
		if was_open and is_inside_tree():
			get_tree().paused = false
			Input.mouse_mode = _prev_mouse_mode
	if was_open != _open:
		open_changed.emit(_open)


func _input(event: InputEvent) -> void:
	if get_tree().paused and not _open:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var kc := (event as InputEventKey).keycode
		if kc == KEY_M or (kc == KEY_ESCAPE and _open):
			_set_open(not _open if kc == KEY_M else false)
			get_viewport().set_input_as_handled()


func _on_overlay_input(event: InputEvent) -> void:
	if not _open:
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		match mb.button_index:
			MOUSE_BUTTON_WHEEL_UP:
				if mb.pressed:
					_target_mpp = clampf(_target_mpp / 1.35, FULL_MIN_MPP, FULL_MAX_MPP)
					_zoom_anchor = mb.position
			MOUSE_BUTTON_WHEEL_DOWN:
				if mb.pressed:
					_target_mpp = clampf(_target_mpp * 1.35, FULL_MIN_MPP, FULL_MAX_MPP)
					_zoom_anchor = mb.position
			MOUSE_BUTTON_LEFT:
				_dragging = mb.pressed
			MOUSE_BUTTON_RIGHT:
				if mb.pressed:
					var wp := _screen_to_world(mb.position)
					_set_open(false)
					teleport_requested.emit(wp)
	elif event is InputEventMouseMotion:
		if _dragging:
			_center -= (event as InputEventMouseMotion).relative * _mpp
			_zoom_anchor = Vector2(-1, -1)
		_overlay.queue_redraw()


# ---------------------------------------------------------------- per-frame

func _process(delta: float) -> void:
	if not _ready_data:
		_poll_load()
	var size := _overlay.size
	if size.x < 2.0:
		return
	if _open:
		if absf(_mpp - _target_mpp) > 1e-4:
			var anchor_world := Vector2.ZERO
			var has_anchor := _zoom_anchor.x >= 0.0
			if has_anchor:
				anchor_world = _screen_to_world(_zoom_anchor)
			_mpp = lerpf(_mpp, _target_mpp, clampf(delta * 14.0, 0.0, 1.0))
			if absf(_mpp - _target_mpp) < _target_mpp * 0.002:
				_mpp = _target_mpp
			if has_anchor:
				_center = anchor_world - (_zoom_anchor - size * 0.5) * _mpp
	else:
		_mpp = _mini_mpp
		_center = _player_pos
		_rot = atan2(_player_cam_fwd.x, -_player_cam_fwd.y)

	var s := 1.0 / _mpp
	var t := Transform2D(-_rot, Vector2(s, s), 0.0, Vector2.ZERO)
	t.origin = size * 0.5 - t.basis_xform(_center)
	_xform = t
	_vp.canvas_transform = t
	_update_lod(size)
	_overlay.queue_redraw()


func _screen_to_world(p: Vector2) -> Vector2:
	return _xform.affine_inverse() * p


func _view_world_rect(size: Vector2) -> Rect2:
	var inv := _xform.affine_inverse()
	var r := Rect2(inv * Vector2.ZERO, Vector2.ZERO)
	r = r.expand(inv * Vector2(size.x, 0)).expand(inv * size).expand(inv * Vector2(0, size.y))
	return r


func _update_lod(size: Vector2) -> void:
	if not _ready_data:
		return
	_bld_layer.visible = _mpp < BUILDING_MAX_MPP
	var band := int(round(log(_mpp) / log(BAND_STEP)))
	var band_mpp := pow(BAND_STEP, band)
	var vr := _view_world_rect(size).grow(TILE * 0.25)
	var k0 := Vector2i(floori(vr.position.x / TILE), floori(vr.position.y / TILE))
	var k1 := Vector2i(floori(vr.end.x / TILE), floori(vr.end.y / TILE))
	for li in range(_layers.size()):
		var vis := _mpp < LAYER_MAX_MPP[li]
		_layers[li].visible = vis
		if not vis:
			continue
		var tiles: Dictionary = _road_tiles[li]
		for ky in range(k0.y, k1.y + 1):
			for kx in range(k0.x, k1.x + 1):
				var tile: RoadTile = tiles.get(Vector2i(kx, ky))
				if tile != null and tile.width_mpp != band_mpp:
					tile.width_mpp = band_mpp
					tile.queue_redraw()
	_band = band


# ---------------------------------------------------------------- loading

func _load_data(dir: String) -> void:
	var out := {}
	var txt := FileAccess.get_file_as_string(dir.path_join("map_data.json"))
	var data = JSON.parse_string(txt) if not txt.is_empty() else null
	if typeof(data) != TYPE_DICTIONARY:
		_loaded = {"error": "map_data.json no encontrado (ejecuta pipeline/build_map.py)"}
		return
	var img := Image.load_from_file(dir.path_join("map_base.png"))
	out["base_img"] = img
	out["bounds"] = data["bounds"]

	# Roads per layer per tile
	var cls_to_layer := {}
	for li in range(LAYER_CLASSES.size()):
		for c in LAYER_CLASSES[li]:
			cls_to_layer[c] = li
	var road_tiles: Array = []
	for _i in range(LAYER_CLASSES.size()):
		road_tiles.append({})
	var names: Array = data["names"]
	var best_street := {}  # key -> label dict
	for r in data["roads"]:
		var cls := int(r[0])
		var flat: Array = r[2]
		var pts := PackedVector2Array()
		pts.resize(flat.size() / 2)
		for i in range(pts.size()):
			pts[i] = Vector2(flat[i * 2], flat[i * 2 + 1])
		var key := Vector2i(floori(pts[0].x / TILE), floori(pts[0].y / TILE))
		var tiles: Dictionary = road_tiles[cls_to_layer[cls]]
		if not tiles.has(key):
			tiles[key] = []
		tiles[key].append([cls, pts])
		var ni := int(r[1])
		if ni >= 0:
			_street_label_candidate(best_street, str(names[ni]), cls, pts)
	out["road_tiles"] = road_tiles

	# Buildings -> triangulated per tile
	var bt := {}
	for b in data["buildings"]:
		var poly := PackedVector2Array()
		poly.resize(b.size() / 2)
		for i in range(poly.size()):
			poly[i] = Vector2(b[i * 2], b[i * 2 + 1])
		var idx := Geometry2D.triangulate_polygon(poly)
		if idx.is_empty():
			continue
		var key := Vector2i(floori(poly[0].x / TILE), floori(poly[0].y / TILE))
		if not bt.has(key):
			bt[key] = []
		bt[key].append([poly, idx])
	var bt_merged := {}
	for key in bt:
		var verts := PackedVector2Array()
		var inds := PackedInt32Array()
		for e in bt[key]:
			var base := verts.size()
			verts.append_array(e[0])
			for i in (e[1] as PackedInt32Array):
				inds.append(base + i)
		bt_merged[key] = [verts, inds]
	out["buildings"] = bt_merged

	# Labels
	var labels: Array = []
	for p in data["places"]:
		var tier := int(p[1])
		labels.append({"k": 0, "t": str(p[0]), "p": Vector2(p[2], p[3]), "mx": PLACE_MAX_MPP[tier], "tier": tier, "pri": float(tier)})
	for p in data["pois"]:
		var tier := int(p[2])
		labels.append({"k": 1, "t": str(p[0]), "c": str(p[1]), "p": Vector2(p[3], p[4]), "mx": POI_MAX_MPP[tier], "tier": tier, "pri": 1.2 + tier})
	for l in best_street.values():
		labels.append(l)
	var grid := {}
	for i in range(labels.size()):
		var lp: Vector2 = labels[i]["p"]
		var gk := Vector2i(floori(lp.x / CELL), floori(lp.y / CELL))
		if not grid.has(gk):
			grid[gk] = []
		grid[gk].append(i)
	out["labels"] = labels
	out["grid"] = grid
	_loaded = out


func _street_label_candidate(best: Dictionary, nm: String, cls: int, pts: PackedVector2Array) -> void:
	var total := 0.0
	for i in range(pts.size() - 1):
		total += pts[i].distance_to(pts[i + 1])
	if total < 40.0:
		return
	var half := total * 0.5
	var acc := 0.0
	var pos := pts[0]
	var ang := 0.0
	for i in range(pts.size() - 1):
		var seg := pts[i].distance_to(pts[i + 1])
		if acc + seg >= half:
			var f := (half - acc) / maxf(seg, 0.001)
			pos = pts[i].lerp(pts[i + 1], f)
			var d := pts[i + 1] - pts[i]
			ang = atan2(d.y, d.x)
			break
		acc += seg
	var key := "%s|%d|%d" % [nm, floori(pos.x / 350.0), floori(pos.y / 350.0)]
	var prev: Dictionary = best.get(key, {})
	if prev.is_empty() or float(prev["len"]) < total:
		best[key] = {"k": 2, "t": nm, "p": pos, "a": ang, "len": total, "mx": STREET_LABEL_MAX_MPP[cls], "pri": 2.5 + cls * 0.4}


func _poll_load() -> void:
	if _load_task < 0 or not WorkerThreadPool.is_task_completed(_load_task):
		return
	WorkerThreadPool.wait_for_task_completion(_load_task)
	_load_task = -1
	if _loaded.has("error"):
		push_warning("GameMap: " + str(_loaded["error"]))
		_ready_data = true
		_bld_layer = Node2D.new()
		return
	var b: Array = _loaded["bounds"]
	var img: Image = _loaded["base_img"]
	if img != null:
		var spr := Sprite2D.new()
		spr.texture = ImageTexture.create_from_image(img)
		spr.centered = false
		spr.position = Vector2(b[0], b[1])
		spr.scale = Vector2((float(b[2]) - float(b[0])) / img.get_width(), (float(b[3]) - float(b[1])) / img.get_height())
		_world.add_child(spr)

	_bld_layer = Node2D.new()
	_world.add_child(_bld_layer)
	var bt: Dictionary = _loaded["buildings"]
	for key in bt:
		var entry: Array = bt[key]
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = entry[0]
		arrays[Mesh.ARRAY_INDEX] = entry[1]
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var mt := MeshTile.new()
		mt.mesh = mesh
		mt.color = BUILDING_COL
		_bld_layer.add_child(mt)

	var road_tiles: Array = _loaded["road_tiles"]
	for li in range(road_tiles.size()):
		var layer_node := Node2D.new()
		_world.add_child(layer_node)
		_layers.append(layer_node)
		var tiles := {}
		var src: Dictionary = road_tiles[li]
		for key in src:
			var rt := RoadTile.new()
			rt.roads = src[key]
			layer_node.add_child(rt)
			tiles[key] = rt
		_road_tiles.append(tiles)

	_labels = _loaded["labels"]
	_label_grid = _loaded["grid"]
	_loaded = {}
	_ready_data = true


# ---------------------------------------------------------------- overlay

func _draw_overlay() -> void:
	var size := _overlay.size
	if _open:
		_draw_labels(size)
	_draw_player(size)
	if _open:
		_draw_full_chrome(size)
	else:
		_draw_mini_chrome(size)


func _draw_labels(size: Vector2) -> void:
	if _labels.is_empty():
		return
	var vr := _view_world_rect(size)
	var c0 := Vector2i(floori(vr.position.x / CELL), floori(vr.position.y / CELL))
	var c1 := Vector2i(floori(vr.end.x / CELL), floori(vr.end.y / CELL))
	var cand: Array = []
	for cy in range(c0.y, c1.y + 1):
		for cx in range(c0.x, c1.x + 1):
			var ids: Array = _label_grid.get(Vector2i(cx, cy), [])
			for i in ids:
				var l: Dictionary = _labels[i]
				if _mpp < float(l["mx"]):
					cand.append(l)
	cand.sort_custom(func(a, b): return float(a["pri"]) < float(b["pri"]))
	var placed: Array[Rect2] = []
	var budget := 220
	for l in cand:
		if budget <= 0:
			break
		var sp: Vector2 = _xform * (l["p"] as Vector2)
		if sp.x < -40 or sp.y < -20 or sp.x > size.x + 40 or sp.y > size.y + 20:
			continue
		match int(l["k"]):
			0:
				if _draw_place(l, sp, placed):
					budget -= 1
			1:
				if _draw_poi(l, sp, placed):
					budget -= 1
			2:
				if _draw_street(l, sp, placed):
					budget -= 1


func _free(r: Rect2, placed: Array[Rect2]) -> bool:
	for o in placed:
		if o.intersects(r):
			return false
	return true


func _draw_place(l: Dictionary, sp: Vector2, placed: Array[Rect2]) -> bool:
	var tier := int(l["tier"])
	var fs: int = [22, 17, 14, 12][tier]
	var text: String = str(l["t"]).to_upper() if tier <= 1 else str(l["t"])
	var w := _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var r := Rect2(sp.x - w * 0.5 - 4, sp.y - fs * 0.8, w + 8, fs * 1.3)
	if not _free(r, placed):
		return false
	placed.append(r)
	var col := Color(0.96, 0.97, 1.0, 0.95) if tier <= 1 else Color(0.82, 0.86, 0.92, 0.9)
	var at := Vector2(sp.x - w * 0.5, sp.y + fs * 0.35)
	_overlay.draw_string_outline(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 4, Color(0.04, 0.06, 0.09, 0.85))
	_overlay.draw_string(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col)
	return true


func _draw_poi(l: Dictionary, sp: Vector2, placed: Array[Rect2]) -> bool:
	var cat := str(l["c"])
	var col: Color = POI_COL.get(cat, Color(0.8, 0.8, 0.8))
	var landmark := cat == "landmark"
	var rad := 5.5 if landmark else 4.0
	var r := Rect2(sp - Vector2(rad + 2, rad + 2), Vector2(rad * 2 + 4, rad * 2 + 4))
	if not _free(r, placed):
		return false
	placed.append(r)
	_overlay.draw_circle(sp, rad + 1.5, Color(0.04, 0.06, 0.09, 0.9))
	_overlay.draw_circle(sp, rad, col)
	if landmark:
		_overlay.draw_circle(sp, 2.0, Color(0.04, 0.06, 0.09, 0.9))
	if _mpp < float(l["mx"]) * 0.55:
		var fs := 12 if landmark else 11
		var text := str(l["t"])
		var w := _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var tr := Rect2(sp.x + rad + 4, sp.y - fs * 0.7, w + 4, fs * 1.3)
		if _free(tr, placed):
			placed.append(tr)
			var at := Vector2(sp.x + rad + 5, sp.y + fs * 0.35)
			_overlay.draw_string_outline(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 3, Color(0.04, 0.06, 0.09, 0.9))
			_overlay.draw_string(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col.lerp(Color.WHITE, 0.45))
	return true


func _draw_street(l: Dictionary, sp: Vector2, placed: Array[Rect2]) -> bool:
	var fs := 11
	var text := str(l["t"])
	var w := _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	if float(l["len"]) / _mpp < w + 16.0:
		return false
	var ang := float(l["a"]) - _rot
	ang = wrapf(ang, -PI, PI)
	if ang > PI * 0.5:
		ang -= PI
	elif ang < -PI * 0.5:
		ang += PI
	var hw := absf(cos(ang)) * w * 0.5 + absf(sin(ang)) * fs * 0.6
	var hh := absf(sin(ang)) * w * 0.5 + absf(cos(ang)) * fs * 0.6
	var r := Rect2(sp.x - hw, sp.y - hh, hw * 2, hh * 2)
	if not _free(r, placed):
		return false
	placed.append(r)
	_overlay.draw_set_transform(sp, ang)
	var at := Vector2(-w * 0.5, fs * 0.35)
	_overlay.draw_string_outline(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 3, Color(0.06, 0.08, 0.11, 0.9))
	_overlay.draw_string(_font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(0.90, 0.92, 0.95))
	_overlay.draw_set_transform(Vector2.ZERO, 0.0)
	return true


func _draw_player(size: Vector2) -> void:
	var sp: Vector2 = _xform * _player_pos
	var d: Vector2 = _xform.basis_xform(_player_fwd).normalized()
	if d.length_squared() < 0.5:
		d = Vector2(0, -1)
	var n := Vector2(-d.y, d.x)
	var s := 9.0 if _open else 8.0
	var tip := sp + d * s * 1.3
	var poly := PackedVector2Array([tip, sp - d * s * 0.8 + n * s * 0.9, sp - d * s * 0.35, sp - d * s * 0.8 - n * s * 0.9])
	var outline := PackedVector2Array(poly)
	outline.append(tip)
	_overlay.draw_colored_polygon(poly, Color(1.0, 1.0, 1.0))
	_overlay.draw_polyline(outline, Color(0.05, 0.07, 0.10, 0.9), 2.0, true)


func _draw_mini_chrome(size: Vector2) -> void:
	# North marker on the frame edge
	var north: Vector2 = _xform.basis_xform(Vector2(0, -1)).normalized()
	var half := size * 0.5 - Vector2(13, 13)
	var k := minf(half.x / maxf(absf(north.x), 1e-4), half.y / maxf(absf(north.y), 1e-4))
	var np := size * 0.5 + north * k
	_overlay.draw_circle(np, 9.0, Color(0.05, 0.07, 0.10, 0.85))
	var fs := 11
	var nw := _font.get_string_size("N", HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	_overlay.draw_string(_font, np + Vector2(-nw * 0.5, fs * 0.38), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1, 1, 1, 0.95))
	# Street name strip
	if not _street.is_empty():
		var sfs := 13
		var sw := _font.get_string_size(_street, HORIZONTAL_ALIGNMENT_LEFT, -1, sfs).x
		var strip := Rect2(0, size.y - 24, size.x, 24)
		_overlay.draw_rect(strip, Color(0.03, 0.05, 0.08, 0.55))
		_overlay.draw_string(_font, Vector2(12, size.y - 7), _street, HORIZONTAL_ALIGNMENT_LEFT, size.x - 24, sfs, Color(0.94, 0.96, 1.0, 0.92))


func _draw_full_chrome(size: Vector2) -> void:
	# Title
	_overlay.draw_string_outline(_font, Vector2(28, 44), "SANTANDER", HORIZONTAL_ALIGNMENT_LEFT, -1, 26, 5, Color(0.03, 0.05, 0.08, 0.8))
	_overlay.draw_string(_font, Vector2(28, 44), "SANTANDER", HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color(1, 1, 1, 0.95))
	if not _ready_data:
		_overlay.draw_string(_font, Vector2(30, 68), "Cargando mapa...", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.7))
	# Hint bar
	var hint := "Rueda: zoom    Arrastrar: mover    Clic derecho: teletransportar    M / Esc: cerrar"
	var hfs := 13
	var hw := _font.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, hfs).x
	var hr := Rect2(size.x * 0.5 - hw * 0.5 - 16, size.y - 46, hw + 32, 28)
	_overlay.draw_style_box(_pill_style(), hr)
	_overlay.draw_string(_font, Vector2(hr.position.x + 16, hr.position.y + 19), hint, HORIZONTAL_ALIGNMENT_LEFT, -1, hfs, Color(0.92, 0.94, 0.98, 0.9))
	# Scale bar
	var target_px := 110.0
	var meters := target_px * _mpp
	var nice := [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
	var m: float = nice[0]
	for v in nice:
		if v <= meters:
			m = v
	var px := m / _mpp
	var base := Vector2(size.x - 40 - px, size.y - 40)
	var c := Color(1, 1, 1, 0.85)
	_overlay.draw_line(base, base + Vector2(px, 0), c, 2.0)
	_overlay.draw_line(base, base + Vector2(0, -6), c, 2.0)
	_overlay.draw_line(base + Vector2(px, 0), base + Vector2(px, -6), c, 2.0)
	var lbl := "%d km" % int(m / 1000) if m >= 1000 else "%d m" % int(m)
	_overlay.draw_string(_font, base + Vector2(0, -10), lbl, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, c)
	# Cursor crosshair + teleport hint
	var mp := _overlay.get_local_mouse_position()
	if Rect2(Vector2.ZERO, size).has_point(mp) and not _dragging:
		var cc := Color(1, 1, 1, 0.6)
		_overlay.draw_arc(mp, 7.0, 0.0, TAU, 20, cc, 1.5, true)
		_overlay.draw_line(mp + Vector2(-12, 0), mp + Vector2(-8, 0), cc, 1.5)
		_overlay.draw_line(mp + Vector2(8, 0), mp + Vector2(12, 0), cc, 1.5)
		_overlay.draw_line(mp + Vector2(0, -12), mp + Vector2(0, -8), cc, 1.5)
		_overlay.draw_line(mp + Vector2(0, 8), mp + Vector2(0, 12), cc, 1.5)


var _pill: StyleBoxFlat


func _pill_style() -> StyleBoxFlat:
	if _pill == null:
		_pill = StyleBoxFlat.new()
		_pill.bg_color = Color(0.03, 0.05, 0.08, 0.7)
		_pill.set_corner_radius_all(14)
	return _pill
