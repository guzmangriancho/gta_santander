class_name DebugHUD
extends CanvasLayer

## Gameplay + diagnostics HUD for PoC 4: speed, simulated gear / gait, mode,
## current chunk, current road_graph street name, terrain slope (%), and nearest POI (<20 m).

@onready var info_label: Label = $Panel/Margin/InfoLabel
@onready var speed_value_label: Label = $SpeedPanel/Margin/VBox/SpeedValueLabel
@onready var gear_state_label: Label = $SpeedPanel/Margin/VBox/GearStateLabel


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
	lines.append("GTA SANTANDER 1:1 · PoC 4 Jugable | FPS: %d | Modo: %s" % [fps, mode_str])
	lines.append(
		"Zona: %s | Chunk: (%d, %d) [Col: %d | Chunks: %d/%d]" % [
			preset_name,
			cc.x,
			cc.y,
			int(stats.get("collision_chunks", 0)),
			int(stats.get("total_active_chunks", 0)),
			int(stats.get("totals", {}).get("active_chunks", 0)),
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
		"Capas -> [F1]Edif:%s [F2]Vias:%s [F3]Peat:%s [F4]POIs:%s [O]Horiz:%s [L]Log:%s" % [
			"ON" if bool(flags.get("buildings", true)) else "OFF",
			"ON" if bool(flags.get("roads", true)) else "OFF",
			"ON" if bool(flags.get("pedestrian", true)) else "OFF",
			"ON" if bool(flags.get("pois", true)) else "OFF",
			"ON" if bool(flags.get("overview", true)) else "OFF",
			"ON" if bool(flags.get("debug_logic", false)) else "OFF",
		]
	)
	lines.append("[1-6] Zonas | [WASD] Mover | [Espacio] Derrape/Saltar | [F] Coche/Peaton | [Tab] Cam. Libre | [R] Reiniciar")
	if not notice.is_empty():
		lines.append("> %s" % notice)
	info_label.text = "\n".join(lines)

	if speed_value_label != null:
		speed_value_label.text = "%d km/h" % int(round(speed_kmh))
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
