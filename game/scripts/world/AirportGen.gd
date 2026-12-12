class_name AirportGen
extends Node3D

## Renders Parayas Airport (LEXJ): runway 11/29 asphalt, markings, perimeter, greybox terminal,
## and physics trimesh colliders for high-speed driving.

var _has_runway: bool = false
var _rw_p0: Vector2 = Vector2.ZERO
var _rw_p1: Vector2 = Vector2.ZERO


func build(world_dir: String) -> void:
	var data: Variant = WorldDataLoader.load_json(world_dir.path_join("airport.json"))
	if data == null or not (data is Dictionary):
		return
	var ap := data as Dictionary

	# 1. Runway 11/29 polygon
	var rw: Array = ap.get("runway_outline", [])
	if rw.size() >= 4:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.set_normal(Vector3.UP)
		st.set_color(Color(0.16, 0.17, 0.19))

		var pts := PackedVector2Array()
		var avg_y := 0.0
		var ring_len := rw.size() - 1 if rw[0] == rw[rw.size() - 1] else rw.size()
		pts.resize(ring_len)
		for i in range(ring_len):
			var p: Array = rw[i]
			pts[i] = Vector2(float(p[0]), float(p[2]))
			avg_y += float(p[1])
		avg_y = (avg_y / float(ring_len)) + 0.14

		var tri := Geometry2D.triangulate_polygon(pts)
		for t in range(0, tri.size(), 3):
			var a := pts[tri[t]]
			var b := pts[tri[t + 1]]
			var c := pts[tri[t + 2]]
			if (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) < 0.0:
				var tmp := b
				b = c
				c = tmp
			st.add_vertex(Vector3(a.x, avg_y, a.y))
			st.add_vertex(Vector3(b.x, avg_y, b.y))
			st.add_vertex(Vector3(c.x, avg_y, c.y))

		var mat := StandardMaterial3D.new()
		mat.vertex_color_use_as_albedo = true
		mat.roughness = 0.85
		var mi := MeshInstance3D.new()
		mi.name = "ParayasRunway"
		mi.mesh = st.commit()
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(mi)
		_attach_collider(mi, 1, "ParayasRunwayCollider")

	# 2. Runway centerline dashed markings
	var cl: Array = ap.get("runway_centerline", [])
	if cl.size() >= 2:
		var p0 := Vector3(float(cl[0][0]), float(cl[0][1]) + 0.22, float(cl[0][2]))
		var p1 := Vector3(float(cl[1][0]), float(cl[1][1]) + 0.22, float(cl[1][2]))
		_rw_p0 = Vector2(p0.x, p0.z)
		_rw_p1 = Vector2(p1.x, p1.z)
		_has_runway = true
		var diff := Vector2(p1.x - p0.x, p1.z - p0.z)
		var total_len := diff.length()
		if total_len > 10.0:
			var dir := diff / total_len
			var perp := Vector2(dir.y, -dir.x) * 0.75
			var mst := SurfaceTool.new()
			mst.begin(Mesh.PRIMITIVE_TRIANGLES)
			mst.set_normal(Vector3.UP)
			mst.set_color(Color(0.95, 0.96, 0.98))
			var s := 45.0
			while s + 30.0 < total_len - 45.0:
				var d0 := Vector2(p0.x, p0.z) + dir * s
				var d1 := Vector2(p0.x, p0.z) + dir * (s + 30.0)
				_emit_quad(mst, d0 + perp, d1 + perp, d1 - perp, d0 - perp, 0.5 * (p0.y + p1.y))
				s += 60.0
			var mmat := StandardMaterial3D.new()
			mmat.vertex_color_use_as_albedo = true
			mmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			var mmi := MeshInstance3D.new()
			mmi.name = "RunwayMarkings"
			mmi.mesh = mst.commit()
			mmi.material_override = mmat
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			add_child(mmi)

	# 3. Parayas Terminal greybox volume (extruded in Camargo outside Santander Catastro)
	var term: Array = ap.get("terminal_outline", [])
	if term.size() >= 3:
		var base_y := float(ap.get("terminal_base_y_m", 3.5))
		var top_y := base_y + float(ap.get("terminal_height_m", 13.5))
		var bot_y := base_y - 4.0
		var ring_len := term.size() - 1 if term[0] == term[term.size() - 1] else term.size()
		var pts := PackedVector2Array()
		pts.resize(ring_len)
		for i in range(ring_len):
			pts[i] = Vector2(float(term[i][0]), float(term[i][2]))
		# Ensure CW
		var area := 0.0
		for i in range(ring_len):
			var j := (i + 1) % ring_len
			area += pts[i].x * pts[j].y - pts[j].x * pts[i].y
		if area < 0.0:
			pts.reverse()

		var tst := SurfaceTool.new()
		tst.begin(Mesh.PRIMITIVE_TRIANGLES)
		tst.set_color(Color(0.46, 0.65, 0.78))
		for i in range(ring_len):
			var a := pts[i]
			var b := pts[(i + 1) % ring_len]
			var d := b - a
			if d.length_squared() < 1e-4:
				continue
			var nrm := Vector3(d.y, 0.0, -d.x).normalized()
			tst.set_normal(nrm)
			var ab := Vector3(a.x, bot_y, a.y)
			var at := Vector3(a.x, top_y, a.y)
			var bb := Vector3(b.x, bot_y, b.y)
			var bt := Vector3(b.x, top_y, b.y)
			tst.add_vertex(ab)
			tst.add_vertex(bt)
			tst.add_vertex(at)
			tst.add_vertex(ab)
			tst.add_vertex(bb)
			tst.add_vertex(bt)

		var rtri := Geometry2D.triangulate_polygon(pts)
		tst.set_normal(Vector3.UP)
		for t in range(0, rtri.size(), 3):
			var p0 := pts[rtri[t]]
			var p1 := pts[rtri[t + 1]]
			var p2 := pts[rtri[t + 2]]
			if (p1.x - p0.x) * (p2.y - p0.y) - (p1.y - p0.y) * (p2.x - p0.x) < 0.0:
				var tmp := p1
				p1 = p2
				p2 = tmp
			tst.add_vertex(Vector3(p0.x, top_y, p0.y))
			tst.add_vertex(Vector3(p1.x, top_y, p1.y))
			tst.add_vertex(Vector3(p2.x, top_y, p2.y))

		var tmat := StandardMaterial3D.new()
		tmat.vertex_color_use_as_albedo = true
		tmat.roughness = 0.65
		var tmi := MeshInstance3D.new()
		tmi.name = "ParayasTerminal"
		tmi.mesh = tst.commit()
		tmi.material_override = tmat
		tmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(tmi)
		_attach_collider(tmi, 4, "ParayasTerminalCollider")


func _attach_collider(mi: MeshInstance3D, layer_bits: int, body_name: String) -> void:
	if mi == null or mi.mesh == null or mi.mesh.get_surface_count() == 0:
		return
	var shape := mi.mesh.create_trimesh_shape()
	if shape == null:
		return
	var body := StaticBody3D.new()
	body.name = body_name
	body.collision_layer = layer_bits
	body.collision_mask = 0
	var col := CollisionShape3D.new()
	col.shape = shape
	body.add_child(col)
	mi.add_child(body)


func is_on_runway(world_pos: Vector3) -> bool:
	if not _has_runway:
		return false
	var p := Vector2(world_pos.x, world_pos.z)
	var closest := Geometry2D.get_closest_point_to_segment(p, _rw_p0, _rw_p1)
	return p.distance_squared_to(closest) <= 35.0 * 35.0


func _emit_quad(st: SurfaceTool, l0: Vector2, l1: Vector2, r1: Vector2, r0: Vector2, y: float) -> void:
	st.add_vertex(Vector3(l0.x, y, l0.y))
	st.add_vertex(Vector3(l1.x, y, l1.y))
	st.add_vertex(Vector3(r1.x, y, r1.y))
	st.add_vertex(Vector3(l0.x, y, l0.y))
	st.add_vertex(Vector3(r1.x, y, r1.y))
	st.add_vertex(Vector3(r0.x, y, r0.y))
