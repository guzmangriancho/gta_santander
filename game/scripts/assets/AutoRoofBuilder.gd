class_name AutoRoofBuilder
extends RefCounted

## Generador procedural puro en CPU de cubiertas 3D con volumen (a dos aguas,
## cuatro aguas, faldones en L/U y planas con peto/casetón) más chimeneas
## ocasionales para edificios automáticos de Catastro.
## Respeta íntegramente los hitos y modelos manuales excluidos.

const TRIM_COLOR := Color(0.88, 0.85, 0.80, 1.0)
const ROOF_COLOR := Color.WHITE


class RoofBucket extends RefCounted:
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var uvs := PackedVector2Array()
	var cols := PackedColorArray()
	var indices := PackedInt32Array()

	func to_dict() -> Dictionary:
		return {
			"verts": verts,
			"norms": norms,
			"uvs": uvs,
			"cols": cols,
			"indices": indices,
		}


static func _push_tri(
	bucket: RoofBucket,
	a: Vector3,
	b: Vector3,
	c: Vector3,
	desired_normal: Vector3,
	col: Color
) -> void:
	var ab: Vector3 = b - a
	var ac: Vector3 = c - a
	var cross_n: Vector3 = ab.cross(ac)
	var len_sq: float = cross_n.length_squared()
	if len_sq < 1e-10:
		return
	var out_n: Vector3 = desired_normal.normalized() if desired_normal.length_squared() > 1e-8 else cross_n.normalized()
	# Godot cull_back espera orden horario (CW) visto desde +out_n: (v1-v0)x(v2-v0).dot(out_n) < 0.
	var v1: Vector3 = b
	var v2: Vector3 = c
	if cross_n.dot(out_n) > 0.0:
		v1 = c
		v2 = b

	var base_i: int = bucket.verts.size()
	bucket.verts.append(a)
	bucket.verts.append(v1)
	bucket.verts.append(v2)
	bucket.norms.append(out_n)
	bucket.norms.append(out_n)
	bucket.norms.append(out_n)
	bucket.uvs.append(Vector2(a.x * 0.5, a.z * 0.5))
	bucket.uvs.append(Vector2(v1.x * 0.5, v1.z * 0.5))
	bucket.uvs.append(Vector2(v2.x * 0.5, v2.z * 0.5))
	bucket.cols.append(col)
	bucket.cols.append(col)
	bucket.cols.append(col)
	bucket.indices.append(base_i)
	bucket.indices.append(base_i + 1)
	bucket.indices.append(base_i + 2)


static func _push_quad(
	bucket: RoofBucket,
	a: Vector3,
	b: Vector3,
	c: Vector3,
	d: Vector3,
	desired_normal: Vector3,
	col: Color
) -> void:
	_push_tri(bucket, a, b, c, desired_normal, col)
	_push_tri(bucket, a, c, d, desired_normal, col)


static func _push_oriented_box(
	bucket: RoofBucket,
	center: Vector3,
	axis_x: Vector3,
	axis_z: Vector3,
	size_xyz: Vector3,
	col: Color
) -> void:
	var hx: float = size_xyz.x * 0.5
	var hy: float = size_xyz.y * 0.5
	var hz: float = size_xyz.z * 0.5
	var vx: Vector3 = axis_x.normalized() * hx
	var vy: Vector3 = Vector3.UP * hy
	var vz: Vector3 = axis_z.normalized() * hz

	var p000 := center - vx - vy - vz
	var p100 := center + vx - vy - vz
	var p110 := center + vx + vy - vz
	var p010 := center - vx + vy - vz
	var p001 := center - vx - vy + vz
	var p101 := center + vx - vy + vz
	var p111 := center + vx + vy + vz
	var p011 := center - vx + vy + vz

	_push_quad(bucket, p001, p101, p111, p011, vz, col)
	_push_quad(bucket, p100, p000, p010, p110, -vz, col)
	_push_quad(bucket, p101, p100, p110, p111, vx, col)
	_push_quad(bucket, p000, p001, p011, p010, -vx, col)
	_push_quad(bucket, p011, p111, p110, p010, Vector3.UP, col)
	_push_quad(bucket, p000, p100, p101, p001, Vector3.DOWN, col)


static func _signed_area(poly: PackedVector2Array) -> float:
	var n: int = poly.size()
	if n < 3:
		return 0.0
	var s: float = 0.0
	for i in range(n):
		var a: Vector2 = poly[i]
		var b: Vector2 = poly[(i + 1) % n]
		s += a.x * b.y - b.x * a.y
	return s * 0.5


static func _clean_ring(raw_ring: Array) -> PackedVector2Array:
	var pts: Array[Vector2] = []
	for ptv in raw_ring:
		if ptv is Array and (ptv as Array).size() >= 2:
			var pa: Array = ptv as Array
			var p := Vector2(float(pa[0]), float(pa[1]))
			if pts.is_empty() or pts[pts.size() - 1].distance_squared_to(p) > 0.0025:
				pts.append(p)
	if pts.size() >= 2 and pts[0].distance_squared_to(pts[pts.size() - 1]) <= 0.0025:
		pts.pop_back()
	if pts.size() < 3:
		return PackedVector2Array()

	# Quitar vértices prácticamente colineales para evitar faldones degenerados
	var simp: Array[Vector2] = []
	var n: int = pts.size()
	for i in range(n):
		var prev_p: Vector2 = pts[(i - 1 + n) % n]
		var cur_p: Vector2 = pts[i]
		var next_p: Vector2 = pts[(i + 1) % n]
		var d1: Vector2 = (cur_p - prev_p)
		var d2: Vector2 = (next_p - cur_p)
		var l1: float = d1.length()
		var l2: float = d2.length()
		if l1 < 0.04 or l2 < 0.04:
			continue
		var cross_v: float = absf(d1.x * d2.y - d1.y * d2.x) / (l1 * l2)
		if cross_v > 0.015 or simp.size() < 3:
			simp.append(cur_p)

	var out := PackedVector2Array(simp if simp.size() >= 3 else pts)
	if _signed_area(out) < 0.0:
		var rev := PackedVector2Array()
		rev.resize(out.size())
		for i in range(out.size()):
			rev[i] = out[out.size() - 1 - i]
		out = rev
	return out


static func _compute_obb(poly: PackedVector2Array) -> Dictionary:
	var hull: PackedVector2Array = Geometry2D.convex_hull(poly)
	if hull.size() < 3:
		hull = poly
	var hn: int = hull.size()
	var best_area: float = 1e18
	var best_u := Vector2(1.0, 0.0)
	var best_v := Vector2(0.0, 1.0)
	var best_min := Vector2.ZERO
	var best_max := Vector2.ZERO

	for i in range(hn):
		var e: Vector2 = hull[(i + 1) % hn] - hull[i]
		var el: float = e.length()
		if el < 1e-5:
			continue
		var u: Vector2 = e / el
		var v: Vector2 = Vector2(-u.y, u.x)
		var min_u: float = 1e12
		var max_u: float = -1e12
		var min_v: float = 1e12
		var max_v: float = -1e12
		for p in hull:
			var pu: float = p.dot(u)
			var pv: float = p.dot(v)
			if pu < min_u: min_u = pu
			if pu > max_u: max_u = pu
			if pv < min_v: min_v = pv
			if pv > max_v: max_v = pv
		var area_b: float = (max_u - min_u) * (max_v - min_v)
		if area_b < best_area:
			best_area = area_b
			best_u = u
			best_v = v
			best_min = Vector2(min_u, min_v)
			best_max = Vector2(max_u, max_v)

	var ext_u: float = best_max.x - best_min.x
	var ext_v: float = best_max.y - best_min.y
	var axis_long: Vector2 = best_u if ext_u >= ext_v else best_v
	var axis_short: Vector2 = Vector2(-axis_long.y, axis_long.x)
	var obb_long: float = maxf(ext_u, ext_v)
	var obb_short: float = minf(ext_u, ext_v)
	var c_u: float = 0.5 * (best_min.x + best_max.x)
	var c_v: float = 0.5 * (best_min.y + best_max.y)
	var center: Vector2 = best_u * c_u + best_v * c_v
	return {
		"center": center,
		"axis_long": axis_long,
		"axis_short": axis_short,
		"obb_long": obb_long,
		"obb_short": obb_short,
		"obb_area": obb_long * obb_short,
	}


static func _classify_roof_group(
	b_key: String,
	max_floors: int,
	year_built: int,
	usage: String,
	is_commercial: bool
) -> int:
	var u: String = usage.strip_edges().to_lower()
	if (
		u.contains("industr")
		or u.contains("agricul")
		or u.contains("almacen")
		or u.contains("agrario")
		or u.contains("transporte")
		or u.contains("estacionamiento")
	):
		return 11
	var b_seed: int = FacadeBuilder.fnv1a_32(b_key)
	var is_civic: bool = u.contains("public") or u.contains("cultur") or u.contains("hotel")
	var is_office: bool = u.contains("office") or u.contains("oficina")

	if (year_built > 0 and year_built <= 1955) or is_civic:
		return 10 if (max_floors <= 8 and not is_office) else 11
	if year_built >= 1950 and year_built <= 1995 and max_floors >= 3:
		return 10 if max_floors <= 6 else 11
	if year_built >= 1985 or max_floors >= 8 or is_office:
		return 10 if (max_floors <= 5 and ((b_seed >> 6) & 3) == 0 and not is_office) else 11
	if max_floors <= 3:
		return 10
	return 10 if (max_floors <= 6 or is_commercial) else 11


static func _centroid(poly: PackedVector2Array) -> Vector2:
	var s := Vector2.ZERO
	if poly.is_empty():
		return s
	for p in poly:
		s += p
	return s / float(poly.size())


static func _point_near_poly(pt: Vector2, poly: PackedVector2Array, tol_m: float) -> bool:
	if Geometry2D.is_point_in_polygon(pt, poly):
		return true
	var tol_sq: float = tol_m * tol_m
	var n: int = poly.size()
	for i in range(n):
		var cp: Vector2 = Geometry2D.get_closest_point_to_segment(pt, poly[i], poly[(i + 1) % n])
		if pt.distance_squared_to(cp) <= tol_sq:
			return true
	return false


static func _emit_flat_roof(
	roof_bucket: RoofBucket,
	trim_bucket: RoofBucket,
	poly: PackedVector2Array,
	obb: Dictionary,
	top_y: float,
	p_seed: int
) -> void:
	var y_deck: float = top_y + 0.04
	var tris: PackedInt32Array = Geometry2D.triangulate_polygon(poly)
	for ti in range(0, tris.size(), 3):
		var a := Vector3(poly[tris[ti]].x, y_deck, poly[tris[ti]].y)
		var b := Vector3(poly[tris[ti + 1]].x, y_deck, poly[tris[ti + 1]].y)
		var c := Vector3(poly[tris[ti + 2]].x, y_deck, poly[tris[ti + 2]].y)
		_push_tri(roof_bucket, a, b, c, Vector3.UP, ROOF_COLOR)

	# Peto perimetral continuo 3D solo en cuerpos principales (>= 28 m2) en tono piedra oscura para evitar bordes blancos en subpartes
	var area_m2: float = absf(_signed_area(poly))
	var para_h: float = 0.34 + 0.16 * (float((p_seed >> 2) & 7) / 7.0)
	var y_bot: float = top_y - 0.04
	var y_top: float = top_y + para_h
	var n: int = poly.size()
	if area_m2 >= 28.0:
		for i in range(n):
			var p0: Vector2 = poly[i]
			var p1: Vector2 = poly[(i + 1) % n]
			var seg: Vector2 = p1 - p0
			var sl: float = seg.length()
			if sl < 1.0:
				continue
			var dir2: Vector2 = seg / sl
			# Para polígono CCW (x right, z down -> area2 > 0), el interior está a la izquierda (-dir.y, dir.x).
			var n_in2 := Vector2(-dir2.y, dir2.x)
			var n_out3 := Vector3(-n_in2.x, 0.0, -n_in2.y)
			var thick: float = 0.24
			var q0: Vector2 = p0 + n_in2 * thick
			var q1: Vector2 = p1 + n_in2 * thick

			var o0b := Vector3(p0.x, y_bot, p0.y)
			var o1b := Vector3(p1.x, y_bot, p1.y)
			var o1t := Vector3(p1.x, y_top, p1.y)
			var o0t := Vector3(p0.x, y_top, p0.y)

			var i0b := Vector3(q0.x, y_bot, q0.y)
			var i1b := Vector3(q1.x, y_bot, q1.y)
			var i1t := Vector3(q1.x, y_top, q1.y)
			var i0t := Vector3(q0.x, y_top, q0.y)

			_push_quad(roof_bucket, o0b, o1b, o1t, o0t, n_out3, ROOF_COLOR)
			_push_quad(roof_bucket, i1b, i0b, i0t, i1t, -n_out3, ROOF_COLOR)
			_push_quad(roof_bucket, o0t, o1t, i1t, i0t, Vector3.UP, ROOF_COLOR)

	# Casetón de escalera/ascensor ocasional en cubiertas planas amplias
	var obb_short: float = float(obb["obb_short"])
	if area_m2 >= 85.0 and obb_short >= 7.0 and int(posmod(p_seed >> 6, 100)) < 55:
		var c2: Vector2 = obb["center"] as Vector2
		var ax_l2: Vector2 = obb["axis_long"] as Vector2
		var ax_s2: Vector2 = obb["axis_short"] as Vector2
		var bw: float = clampf(float(obb["obb_long"]) * 0.22, 2.4, 3.8)
		var bd: float = clampf(obb_short * 0.26, 2.2, 3.2)
		var bh: float = 2.05
		var fits: bool = true
		for sx in [-0.55, 0.55]:
			for sz in [-0.55, 0.55]:
				var corner: Vector2 = c2 + ax_l2 * (bw * sx) + ax_s2 * (bd * sz)
				if not Geometry2D.is_point_in_polygon(corner, poly):
					fits = false
					break
			if not fits:
				break
		if fits:
			_push_oriented_box(
				trim_bucket,
				Vector3(c2.x, top_y + bh * 0.5 - 0.05, c2.y),
				Vector3(ax_l2.x, 0.0, ax_l2.y),
				Vector3(ax_s2.x, 0.0, ax_s2.y),
				Vector3(bw, bh + 0.1, bd),
				TRIM_COLOR
			)


static func _emit_pitched_box_roof(
	roof_bucket: RoofBucket,
	trim_bucket: RoofBucket,
	obb: Dictionary,
	top_y: float,
	p_seed: int,
	is_hipped: bool,
	allow_overhang: bool
) -> float:
	var c2: Vector2 = obb["center"] as Vector2
	var ax_l: Vector2 = obb["axis_long"] as Vector2
	var ax_s: Vector2 = obb["axis_short"] as Vector2
	var hl: float = float(obb["obb_long"]) * 0.5
	var hs: float = float(obb["obb_short"]) * 0.5

	var overhang: float = 0.16 if allow_overhang else 0.0
	var hl_o: float = hl + overhang
	var hs_o: float = hs + overhang
	var slope_deg: float = 21.0 + 5.5 * (float((p_seed >> 4) & 7) / 7.0)
	var ridge_h: float = clampf(hs * tan(deg_to_rad(slope_deg)), 0.95, 3.15)
	var y_eave: float = top_y + 0.04
	var y_ridge: float = top_y + ridge_h

	# 4 esquinas del alero en orden CCW visto desde arriba
	var c00: Vector2 = c2 - ax_l * hl_o - ax_s * hs_o
	var c10: Vector2 = c2 + ax_l * hl_o - ax_s * hs_o
	var c11: Vector2 = c2 + ax_l * hl_o + ax_s * hs_o
	var c01: Vector2 = c2 - ax_l * hl_o + ax_s * hs_o

	var e00 := Vector3(c00.x, y_eave, c00.y)
	var e10 := Vector3(c10.x, y_eave, c10.y)
	var e11 := Vector3(c11.x, y_eave, c11.y)
	var e01 := Vector3(c01.x, y_eave, c01.y)

	var ridge_inset: float = clampf(0.85 * hs, 1.1, hl * 0.88) if is_hipped else 0.0
	var r_half: float = maxf(0.0, hl_o - ridge_inset)
	var r0_2: Vector2 = c2 - ax_l * r_half
	var r1_2: Vector2 = c2 + ax_l * r_half
	var r0 := Vector3(r0_2.x, y_ridge, r0_2.y)
	var r1 := Vector3(r1_2.x, y_ridge, r1_2.y)

	# Faldones laterales largos
	var n_side_a := Vector3(-ax_s.x * ridge_h, hs_o, -ax_s.y * ridge_h).normalized()
	var n_side_b := Vector3(ax_s.x * ridge_h, hs_o, ax_s.y * ridge_h).normalized()
	if is_hipped and r_half <= 0.05:
		var apex := Vector3(c2.x, y_ridge, c2.y)
		_push_tri(roof_bucket, e00, e10, apex, n_side_a, ROOF_COLOR)
		_push_tri(roof_bucket, e11, e01, apex, n_side_b, ROOF_COLOR)
		_push_tri(roof_bucket, e01, e00, apex, Vector3(-ax_l.x, 0.7, -ax_l.y), ROOF_COLOR)
		_push_tri(roof_bucket, e10, e11, apex, Vector3(ax_l.x, 0.7, ax_l.y), ROOF_COLOR)
	elif is_hipped:
		_push_quad(roof_bucket, e00, e10, r1, r0, n_side_a, ROOF_COLOR)
		_push_quad(roof_bucket, e11, e01, r0, r1, n_side_b, ROOF_COLOR)
		var n_end_a := Vector3(-ax_l.x * ridge_h, maxf(0.5, hl_o - r_half), -ax_l.y * ridge_h).normalized()
		var n_end_b := Vector3(ax_l.x * ridge_h, maxf(0.5, hl_o - r_half), ax_l.y * ridge_h).normalized()
		_push_tri(roof_bucket, e01, e00, r0, n_end_a, ROOF_COLOR)
		_push_tri(roof_bucket, e10, e11, r1, n_end_b, ROOF_COLOR)
	else:
		_push_quad(roof_bucket, e00, e10, r1, r0, n_side_a, ROOF_COLOR)
		_push_quad(roof_bucket, e11, e01, r0, r1, n_side_b, ROOF_COLOR)
		# Hastiales triangulares cerrados
		var g00 := Vector3(c00.x, top_y - 0.02, c00.y)
		var g01 := Vector3(c01.x, top_y - 0.02, c01.y)
		var g10 := Vector3(c10.x, top_y - 0.02, c10.y)
		var g11 := Vector3(c11.x, top_y - 0.02, c11.y)
		_push_tri(trim_bucket, g01, g00, r0, Vector3(-ax_l.x, 0.0, -ax_l.y), TRIM_COLOR)
		_push_tri(trim_bucket, g10, g11, r1, Vector3(ax_l.x, 0.0, ax_l.y), TRIM_COLOR)

	# Tapa inferior del alero si vuela sobre la fachada para que sea sólida desde la calle
	if overhang > 0.01:
		_push_quad(trim_bucket, e00, e01, e11, e10, Vector3.DOWN, TRIM_COLOR)
	return ridge_h


static func _try_emit_faldones_inset(
	roof_bucket: RoofBucket,
	poly: PackedVector2Array,
	obb: Dictionary,
	top_y: float,
	p_seed: int
) -> float:
	var hs: float = float(obb["obb_short"]) * 0.5
	var inset: float = clampf(hs * 0.45, 1.25, 3.2)
	var inner_polys: Array[PackedVector2Array] = Geometry2D.offset_polygon(poly, -inset)
	if inner_polys.size() != 1:
		return -1.0
	var inner: PackedVector2Array = inner_polys[0]
	if inner.size() < 3 or absf(_signed_area(inner)) < 6.0:
		return -1.0
	for pt in inner:
		if not Geometry2D.is_point_in_polygon(pt, poly):
			return -1.0

	# Asegurar inner en sentido horario respecto a poly CCW para formar un anillo simple al unir con puente
	if _signed_area(inner) > 0.0:
		var rev := PackedVector2Array()
		rev.resize(inner.size())
		for i in range(inner.size()):
			rev[i] = inner[inner.size() - 1 - i]
		inner = rev

	var best_d2: float = 1e18
	var best_oi: int = 0
	var best_ii: int = 0
	for oi in range(poly.size()):
		for ii in range(inner.size()):
			var d2: float = poly[oi].distance_squared_to(inner[ii])
			if d2 < best_d2:
				best_d2 = d2
				best_oi = oi
				best_ii = ii

	var n_out: int = poly.size()
	var n_in: int = inner.size()
	var bridged := PackedVector2Array()
	var is_inner_v: Array[bool] = []
	for k in range(n_out + 1):
		var idx_o: int = (best_oi + k) % n_out
		bridged.append(poly[idx_o])
		is_inner_v.append(false)
	for k in range(n_in + 1):
		var idx_i: int = (best_ii + k) % n_in
		bridged.append(inner[idx_i])
		is_inner_v.append(true)

	var tris_skirt: PackedInt32Array = Geometry2D.triangulate_polygon(bridged)
	var tris_crown: PackedInt32Array = Geometry2D.triangulate_polygon(inner)
	if tris_skirt.is_empty() or tris_crown.is_empty():
		return -1.0

	var slope_deg: float = 20.0 + 4.0 * (float((p_seed >> 4) & 7) / 7.0)
	var ridge_h: float = clampf(inset * tan(deg_to_rad(slope_deg)), 0.85, 2.35)
	var y_eave: float = top_y + 0.04
	var y_crown: float = top_y + ridge_h

	for ti in range(0, tris_skirt.size(), 3):
		var i0: int = tris_skirt[ti]
		var i1: int = tris_skirt[ti + 1]
		var i2: int = tris_skirt[ti + 2]
		var v0 := Vector3(bridged[i0].x, y_crown if is_inner_v[i0] else y_eave, bridged[i0].y)
		var v1 := Vector3(bridged[i1].x, y_crown if is_inner_v[i1] else y_eave, bridged[i1].y)
		var v2 := Vector3(bridged[i2].x, y_crown if is_inner_v[i2] else y_eave, bridged[i2].y)
		var fn: Vector3 = (v1 - v0).cross(v2 - v0)
		if fn.y < 0.0:
			fn = -fn
		_push_tri(roof_bucket, v0, v1, v2, fn.normalized(), ROOF_COLOR)

	for ti in range(0, tris_crown.size(), 3):
		var a := Vector3(inner[tris_crown[ti]].x, y_crown, inner[tris_crown[ti]].y)
		var b := Vector3(inner[tris_crown[ti + 1]].x, y_crown, inner[tris_crown[ti + 1]].y)
		var c := Vector3(inner[tris_crown[ti + 2]].x, y_crown, inner[tris_crown[ti + 2]].y)
		_push_tri(roof_bucket, a, b, c, Vector3.UP, ROOF_COLOR)

	return ridge_h


static func _emit_chimneys(
	trim_bucket: RoofBucket,
	poly: PackedVector2Array,
	obb: Dictionary,
	top_y: float,
	ridge_h: float,
	p_seed: int
) -> int:
	var area_m2: float = absf(_signed_area(poly))
	if area_m2 < 35.0 or int(posmod(p_seed >> 9, 100)) >= 28:
		return 0
	var count: int = 2 if (area_m2 >= 165.0 and ((p_seed >> 11) & 1) == 0) else 1
	var c2: Vector2 = obb["center"] as Vector2
	var ax_l: Vector2 = obb["axis_long"] as Vector2
	var ax_s: Vector2 = obb["axis_short"] as Vector2
	var hl: float = float(obb["obb_long"]) * 0.5
	var hs: float = float(obb["obb_short"]) * 0.5

	var placed: int = 0
	for k in range(count):
		var t_long: float = 0.0
		if count == 1:
			t_long = lerpf(-0.45 * hl, 0.45 * hl, float((p_seed >> 12) & 7) / 7.0)
		else:
			t_long = (-0.42 if k == 0 else 0.42) * hl
		var t_short: float = clampf(0.18 * hs, 0.35, 1.35) * (1.0 if ((p_seed >> (15 + k)) & 1) == 0 else -1.0)
		var pos2: Vector2 = c2 + ax_l * t_long + ax_s * t_short
		if not Geometry2D.is_point_in_polygon(pos2, poly):
			pos2 = _centroid(poly)
			if not Geometry2D.is_point_in_polygon(pos2, poly):
				continue
		# Asegurar que la base queda dentro de los 4 bordes
		var ok_margins: bool = true
		for sx in [-0.35, 0.35]:
			for sz in [-0.35, 0.35]:
				if not Geometry2D.is_point_in_polygon(pos2 + Vector2(sx, sz), poly):
					ok_margins = false
					break
			if not ok_margins:
				break
		if not ok_margins:
			continue

		var base_y: float = top_y + maxf(0.05, ridge_h * 0.35) - 0.35
		var top_chim: float = top_y + ridge_h + 0.58
		var ch_h: float = maxf(0.85, top_chim - base_y)
		var ax3 := Vector3(ax_l.x, 0.0, ax_l.y)
		var az3 := Vector3(ax_s.x, 0.0, ax_s.y)
		_push_oriented_box(trim_bucket, Vector3(pos2.x, base_y + ch_h * 0.5, pos2.y), ax3, az3, Vector3(0.54, ch_h, 0.54), TRIM_COLOR)
		_push_oriented_box(trim_bucket, Vector3(pos2.x, base_y + ch_h + 0.04, pos2.y), ax3, az3, Vector3(0.66, 0.10, 0.66), TRIM_COLOR)
		placed += 1
	return placed


static func compute_chunk_roof_arrays(b_raw: Dictionary, excluded_refs: Dictionary) -> Dictionary:
	var terracotta := RoofBucket.new()
	var slate := RoofBucket.new()
	var trim := RoofBucket.new()
	var stats := {
		"roof_count": 0,
		"plana": 0,
		"dos_aguas": 0,
		"cuatro_aguas": 0,
		"faldones_inset": 0,
		"chimney_count": 0,
	}
	if b_raw.is_empty():
		return {"terracotta": terracotta.to_dict(), "slate": slate.to_dict(), "trim": trim.to_dict(), "stats": stats}

	var b_list_v: Variant = b_raw.get("buildings", [])
	if not (b_list_v is Array):
		return {"terracotta": terracotta.to_dict(), "slate": slate.to_dict(), "trim": trim.to_dict(), "stats": stats}

	for bv in (b_list_v as Array):
		if not (bv is Dictionary):
			continue
		var b: Dictionary = bv as Dictionary
		var raw_k: String = str(b.get("ref_catastro", ""))
		if raw_k.is_empty():
			raw_k = str(b.get("id", ""))
		var b_key: String = FacadeBuilder.clean_key(raw_k)
		if not b_key.is_empty() and excluded_refs.has(b_key):
			continue

		var usage: String = str(b.get("usage_catastro", ""))
		var usage_low: String = usage.strip_edges().to_lower()
		var year_built: int = str(b.get("year_built", "0")).to_int()
		var is_commercial: bool = bool(b.get("is_commercial", false))
		var parts_v: Variant = b.get("parts", [])
		if not (parts_v is Array):
			continue
		var parts: Array = parts_v as Array

		var valid_parts: Array[Dictionary] = []
		var max_floors: int = 1
		for pi in range(parts.size()):
			var pv: Variant = parts[pi]
			if not (pv is Dictionary):
				continue
			var part: Dictionary = pv as Dictionary
			if FacadeBuilder.is_custom_landmark_part(part) or bool(part.get("is_ground_or_courtyard", false)):
				continue
			var h_m: float = float(part.get("height_m", 0.0))
			if h_m < 2.8:
				continue
			var raw_ring_v: Variant = part.get("outer_ring_local", [])
			if not (raw_ring_v is Array):
				continue
			var poly: PackedVector2Array = _clean_ring(raw_ring_v as Array)
			var area_m2: float = absf(_signed_area(poly))
			if poly.size() < 3 or area_m2 < 14.0:
				continue
			var obb: Dictionary = _compute_obb(poly)
			if float(obb["obb_short"]) < 2.6:
				continue
			var fl: int = maxi(1, int(part.get("floors_cleaned", 1)))
			max_floors = maxi(max_floors, fl)
			var top_y: float = float(part.get("base_elevation_m", 0.0)) + h_m
			valid_parts.append({
				"part_index": pi,
				"poly": poly,
				"area_m2": area_m2,
				"obb": obb,
				"floors": fl,
				"top_y": top_y,
				"centroid": _centroid(poly),
			})

		if valid_parts.is_empty():
			continue

		var roof_g: int = _classify_roof_group(b_key, max_floors, year_built, usage, is_commercial)
		var roof_bucket: RoofBucket = terracotta if roof_g == 10 else slate
		var is_ind: bool = usage_low.contains("3_industrial") or usage_low.contains("2_agriculture") or usage_low.contains("industr") or usage_low.contains("almacen") or usage_low.contains("agrario") or usage_low.contains("transporte")

		for i in range(valid_parts.size()):
			var vp: Dictionary = valid_parts[i]
			var cent: Vector2 = vp["centroid"] as Vector2
			var top_y: float = float(vp["top_y"])
			var covered: bool = false
			for j in range(valid_parts.size()):
				if i == j:
					continue
				var other: Dictionary = valid_parts[j]
				if float(other["top_y"]) > top_y + 0.5 and Geometry2D.is_point_in_polygon(cent, other["poly"] as PackedVector2Array):
					covered = true
					break
			if covered:
				continue

			var poly: PackedVector2Array = vp["poly"] as PackedVector2Array
			var obb: Dictionary = vp["obb"] as Dictionary
			var area_m2: float = float(vp["area_m2"])
			var obb_area: float = maxf(1.0, float(obb["obb_area"]))
			var rect_ratio: float = area_m2 / obb_area
			var obb_short: float = float(obb["obb_short"])
			var aspect: float = float(obb["obb_long"]) / maxf(0.1, obb_short)
			var floors: int = int(vp["floors"])
			var p_seed: int = FacadeBuilder.fnv1a_32(b_key + "|" + str(vp["part_index"]))

			var force_flat: bool = is_ind or obb_short < 3.2 or obb_short > 24.0
			if not force_flat:
				if floors >= 10:
					force_flat = true
				elif floors == 9 and int(posmod(p_seed >> 3, 100)) < 55:
					force_flat = true
				elif year_built >= 1990 and int(posmod(p_seed >> 3, 100)) < 55:
					force_flat = true
				elif roof_g == 11 and int(posmod(p_seed >> 3, 100)) < 22:
					force_flat = true
				elif int(posmod(p_seed >> 3, 100)) < 10:
					force_flat = true

			var roof_done: bool = false
			if not force_flat and rect_ratio >= 0.84:
				# Verificar que las esquinas OBB no sobresalen fuera de la huella real
				var c2: Vector2 = obb["center"] as Vector2
				var ax_l: Vector2 = obb["axis_long"] as Vector2 * (float(obb["obb_long"]) * 0.5)
				var ax_s: Vector2 = obb["axis_short"] as Vector2 * (obb_short * 0.5)
				var obb_fits: bool = true
				for cs in [c2 - ax_l - ax_s, c2 + ax_l - ax_s, c2 + ax_l + ax_s, c2 - ax_l + ax_s]:
					if not _point_near_poly(cs, poly, 0.35):
						obb_fits = false
						break
				if obb_fits:
					var allow_overhang: bool = rect_ratio >= 0.95
					var pick_hipped: bool = (int(posmod(p_seed >> 5, 100)) < 28) if aspect >= 1.45 else (int(posmod(p_seed >> 5, 100)) < 65)
					var rh: float = _emit_pitched_box_roof(roof_bucket, trim, obb, top_y, p_seed, pick_hipped, allow_overhang)
					if pick_hipped:
						stats["cuatro_aguas"] = int(stats["cuatro_aguas"]) + 1
					else:
						stats["dos_aguas"] = int(stats["dos_aguas"]) + 1
					stats["chimney_count"] = int(stats["chimney_count"]) + _emit_chimneys(trim, poly, obb, top_y, rh, p_seed)
					roof_done = true

			if not roof_done and not force_flat and area_m2 >= 35.0:
				var rh_f: float = _try_emit_faldones_inset(roof_bucket, poly, obb, top_y, p_seed)
				if rh_f > 0.0:
					stats["faldones_inset"] = int(stats["faldones_inset"]) + 1
					stats["chimney_count"] = int(stats["chimney_count"]) + _emit_chimneys(trim, poly, obb, top_y, rh_f, p_seed)
					roof_done = true

			if not roof_done:
				# Cubierta plana con peto perimetral (material de pizarra/grava mate)
				_emit_flat_roof(slate, trim, poly, obb, top_y, p_seed)
				stats["plana"] = int(stats["plana"]) + 1

			stats["roof_count"] = int(stats["roof_count"]) + 1

	return {
		"terracotta": terracotta.to_dict(),
		"slate": slate.to_dict(),
		"trim": trim.to_dict(),
		"stats": stats,
	}
