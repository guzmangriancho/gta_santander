class_name AssetInspector
extends RefCounted

## Inspector en tiempo real (F6) bajo el cursor (o retícula central si el ratón está capturado).
## Muestra IDs estables, coordenadas locales de chunk + mundo y genera JSON listo para [K] copiar.


static func inspect_from_camera(
	cam: Camera3D,
	world_manager: WorldManager,
	max_dist: float = 160.0
) -> Dictionary:
	if cam == null or world_manager == null:
		return {}
	var vp: Viewport = cam.get_viewport()
	var w3d: World3D = cam.get_world_3d()
	if vp == null or w3d == null:
		return {}
	var space_state := w3d.direct_space_state
	if space_state == null:
		return {}

	var screen_pos: Vector2
	if Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED:
		screen_pos = vp.get_visible_rect().size * 0.5
	else:
		screen_pos = vp.get_mouse_position()

	var origin: Vector3 = cam.project_ray_origin(screen_pos)
	var dir: Vector3 = cam.project_ray_normal(screen_pos)
	var end_pos: Vector3 = origin + dir * max_dist

	var q := PhysicsRayQueryParameters3D.create(origin, end_pos, 7)
	q.hit_from_inside = false
	var hit := space_state.intersect_ray(q)
	if hit.is_empty():
		return {}

	var hit_pos: Vector3 = hit["position"] as Vector3
	var hit_nrm: Vector3 = hit.get("normal", Vector3.UP) as Vector3
	var col_obj: Variant = hit.get("collider")
	var col_name := str((col_obj as Node).name) if (col_obj is Node) else ""

	var info := world_manager.identify_world_hit(hit_pos, hit_nrm, col_name)
	if col_obj is Node and col_obj.has_meta("placed_item"):
		info["placed_item"] = col_obj.get_meta("placed_item")
	info["hit_pos"] = hit_pos
	info["hit_normal"] = hit_nrm
	info["collider_name"] = col_name
	info["distance_m"] = origin.distance_to(hit_pos)
	return info


static func build_clipboard_snippet(info: Dictionary) -> String:
	var kind := str(info.get("kind", "terreno"))
	var pos: Vector3 = info.get("hit_pos", Vector3.ZERO) as Vector3
	var local_xz: Vector2 = info.get("chunk_local_xz", Vector2(pos.x, pos.z)) as Vector2
	match kind:
		"fachada":
			return JSON.stringify({
				"face_id": str(info.get("face_id", "")),
				"material": "tex_revoco",
				"zocalo_material": "tex_piedra",
				"ventanas": "marco_vano_m",
				"altura_antepecho_m": 0.92,
				"contraventanas": false,
				"balcon": true,
				"planta_baja": {
					"tipo": "tienda" if bool(info.get("is_commercial", false)) else "portal",
				},
			}, "  ")
		"plaza":
			return JSON.stringify({
				"id": str(info.get("surface_id", "")),
				"surface_id": str(info.get("surface_id", "")),
				"material": "tex_adoquin",
				"y_offset": 0.025,
			}, "  ")
		"acera":
			return JSON.stringify({
				"id": str(info.get("walkway_id", "")),
				"walkway_id": str(info.get("walkway_id", "")),
				"material": "tex_baldosa",
				"ancho_m": snappedf(float(info.get("width_m", 2.0)), 0.1),
				"y_offset": 0.025,
			}, "  ")
		_:
			return JSON.stringify({
				"id": "objeto_%s" % str(info.get("chunk_id", "local")),
				"asset_id": "banco_sardinero_camello",
				"pos_xz": [snappedf(pos.x, 0.01), snappedf(pos.z, 0.01)],
				"coord_local_xz": [snappedf(local_xz.x, 0.01), snappedf(local_xz.y, 0.01)],
				"rot_deg": 0.0,
				"snap_to_ground": true,
				"y_offset": 0.0,
			}, "  ")
