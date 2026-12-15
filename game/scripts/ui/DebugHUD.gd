class_name DebugHUD
extends CanvasLayer

## Gameplay + diagnostics HUD for PoC 4: speed, simulated gear / gait, mode,
## current chunk, current road_graph street name, terrain slope (%), and nearest POI (<20 m).

@onready var info_label: Label = $Panel/Margin/InfoLabel
@onready var speed_value_label: Label = $SpeedPanel/Margin/VBox/SpeedValueLabel
@onready var gear_state_label: Label = $SpeedPanel/Margin/VBox/GearStateLabel
@onready var crosshair: Label = $Crosshair
@onready var inspector_panel: PanelContainer = $InspectorPanel
@onready var inspector_label: Label = $InspectorPanel/Margin/InspectorLabel
@onready var panel: PanelContainer = $Panel

var debug_visible := false
var _notice_label: Label


func _ready() -> void:
	_notice_label = Label.new()
	_notice_label.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_notice_label.offset_top = 22.0
	_notice_label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_notice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_notice_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_notice_label.add_theme_font_size_override("font_size", 15)
	_notice_label.add_theme_color_override("font_color", Color(1, 1, 1, 0.9))
	_notice_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	_notice_label.add_theme_constant_override("outline_size", 5)
	add_child(_notice_label)
	info_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	get_viewport().size_changed.connect(_size_debug_panel)
	_size_debug_panel()
	set_debug_visible(debug_visible)


func _size_debug_panel() -> void:
	panel.offset_right = minf(1010.0, get_viewport().get_visible_rect().size.x - 14.0)


func set_debug_visible(v: bool) -> void:
	debug_visible = v
	if panel != null:
		panel.visible = v
	if gear_state_label != null:
		gear_state_label.visible = v


func update_hud(
	stats: Dictionary,
	flags: Dictionary,
	tele: Dictionary,
	preset_name: String,
) -> void:
	if info_label == null:
		return

	var fps := int(Engine.get_frames_per_second())
	var cc: Vector2i = stats.get("cam_chunk", Vector2i(-1, -1))
	var mode_str := str(tele.get("mode", "Coche"))
	var speed_kmh := float(tele.get("speed_kmh", 0.0))
	var gear_or_pace := str(tele.get("gear_or_pace", "N"))
	var street := str(tele.get("street", "Fuera de calzada"))
	var slope_pct := float(tele.get("slope_pct", 0.0))
	var nearest_poi: Dictionary = tele.get("nearest_poi", {})
	var notice := str(tele.get("notice", ""))

	var poi_text := "Ninguno (<20 m)"
	if not nearest_poi.is_empty():
		poi_text = "%s [%s] (%.1f m)" % [
			str(nearest_poi.get("name", "Comercio")),
			_category_es(str(nearest_poi.get("category", "other"))),
			float(nearest_poi.get("dist_m", 0.0)),
		]

	var lines: Array[String] = []
	var frame_ms := Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
	var draw_calls := int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	var tris_k := Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1000.0
	lines.append(
		"GTA SANTANDER 1:1 | FPS: %d · proceso %.1f ms | DC: %d | Tris: %.0fk | Modo: %s | [F8]%s [F9]Occ:%s" % [
			fps,
			frame_ms,
			draw_calls,
			tris_k,
			mode_str,
			str(stats.get("quality_preset", "Equilibrado")),
			"ON" if bool(stats.get("occlusion_enabled", true)) else "OFF",
		]
	)
	lines.append(
		"Zona: %s | Chunk: (%d, %d) [Col: %d | Occ: %d | Chunks: %d/%d] | Assets: %d inst (%d MM)" % [
			preset_name,
			cc.x,
			cc.y,
			int(stats.get("collision_chunks", 0)),
			int(stats.get("occluder_chunks", 0)),
			int(stats.get("total_active_chunks", 0)),
			int(stats.get("totals", {}).get("active_chunks", 0)),
			int(stats.get("asset_instances", 0)),
			int(stats.get("asset_mm_groups", 0)),
		]
	)
	lines.append(
		"Calle: %s | Pendiente: %+.1f%% | POI <20m: %s" % [
			street,
			slope_pct,
			poi_text,
		]
	)
	lines.append(
		"Capas -> [F1]Edif:%s [F2]Vias:%s [F3]Peat:%s [F4]POIs:%s [F7]Auto:%s [O]Horiz:%s [L]Log:%s" % [
			"ON" if bool(flags.get("buildings", true)) else "OFF",
			"ON" if bool(flags.get("roads", true)) else "OFF",
			"ON" if bool(flags.get("pedestrian", true)) else "OFF",
			"ON" if bool(flags.get("pois", true)) else "OFF",
			"ON" if bool(flags.get("auto_facades", true)) else "OFF",
			"ON" if bool(flags.get("overview", true)) else "OFF",
			"ON" if bool(flags.get("debug_logic", false)) else "OFF",
		]
	)
	lines.append("[1-0] Zonas | [Mayús+7-0] A pie | [F5] Recargar | [F6] Insp [K] | [F8] Distancia | [F9] Oclusion | [F] Coche/Peaton | [Tab] Libre | [R] Reset")
	if not notice.is_empty():
		lines.append("> %s" % notice)
	if debug_visible:
		var performance: String = tele.get("performance_text", "")
		if not performance.is_empty():
			lines.append(performance)
		info_label.text = "\n".join(lines)
	if _notice_label != null:
		_notice_label.text = notice if not debug_visible else ""

	var insp_active := bool(tele.get("inspector_active", false))
	if crosshair != null:
		crosshair.visible = insp_active
	if inspector_panel != null:
		inspector_panel.visible = insp_active
		if insp_active and inspector_label != null:
			inspector_label.text = _format_inspector_text(tele.get("inspector_data", {}))

	if speed_value_label != null:
		speed_value_label.text = "%d" % int(round(speed_kmh))
	if gear_state_label != null:
		var state_tags: Array[String] = []
		if mode_str == "Coche":
			state_tags.append("Marcha: %s" % gear_or_pace)
			if bool(tele.get("handbrake", false)):
				state_tags.append("FRENO MANO")
			elif bool(tele.get("drifting", false)):
				state_tags.append("DRIFT")
			if bool(tele.get("in_water", false)):
				state_tags.append("AGUA [R]")
		elif mode_str == "Peatón":
			state_tags.append("Ritmo: %s ([Shift]/[Alt]/[C])" % gear_or_pace)
		else:
			state_tags.append("Vuelo libre (Rueda/Shift)")
		gear_state_label.text = " · ".join(state_tags)


func _category_es(cat: String) -> String:
	match cat:
		"shop":
			return "Comercio"
		"bar_restaurant":
			return "Hostelería"
		"hotel":
			return "Alojamiento"
		"culture_landmark", "landmark_feature":
			return "Cultura/Hito"
		"nightlife":
			return "Ocio"
		"service":
			return "Servicio"
		_:
			return "POI"


func _format_inspector_text(data: Dictionary) -> String:
	if data.is_empty():
		return "[F6] Inspector activo · apunta (<160 m) a fachada, plaza, acera o terreno"
	var pos: Vector3 = data.get("hit_pos", Vector3.ZERO) as Vector3
	var local_xz: Vector2 = data.get("chunk_local_xz", Vector2(pos.x, pos.z)) as Vector2
	var kind := str(data.get("kind", "terreno"))
	var lines: Array[String] = []
	lines.append("[F6] INSPECTOR (%s) · chunk: %s · [K] Copiar JSON" % [kind.to_upper(), str(data.get("chunk_id", "?"))])
	lines.append("Local chunk (x, z): (%.2f, %.2f) | Mundo: (%.2f, %.2f, %.2f) | %.1f m" % [
		local_xz.x, local_xz.y, pos.x, pos.y, pos.z, float(data.get("distance_m", 0.0))
	])
	match kind:
		"fachada":
			lines.append("face_id: %s" % str(data.get("face_id", "")))
			lines.append("Medidas: %.2f x %.2f m | %d plantas | Orient: %s" % [
				float(data.get("width_m", 0.0)),
				float(data.get("height_m", 0.0)),
				int(data.get("floors", 1)),
				str(data.get("cardinal", "?")),
			])
			var pois: Array = data.get("pois", [])
			if not pois.is_empty():
				var names: Array[String] = []
				for p in pois:
					names.append(str(p.get("name", "")))
				lines.append("POIs: %s" % ", ".join(names))
		"plaza":
			lines.append("surface_id: %s (%s, %.0f m2)" % [
				str(data.get("surface_id", "")),
				str(data.get("zone_type", "plaza")),
				float(data.get("area_m2", 0.0)),
			])
		"acera":
			lines.append("walkway_id: %s | %s (%.1f m)" % [
				str(data.get("walkway_id", "")),
				str(data.get("name", data.get("kind_osm", "footway"))),
				float(data.get("width_m", 2.0)),
			])
		"calzada":
			lines.append("Calle: %s" % str(data.get("street", "")))
	var placed: Dictionary = data.get("placed_item", {})
	if not placed.is_empty():
		lines.append("Asset cercano [%s]: %s (%s)" % [
			str(placed.get("layer", "")),
			str(placed.get("id", "")),
			str(placed.get("zone", "")),
		])
	return "\n".join(lines)
