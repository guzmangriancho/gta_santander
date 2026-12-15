class_name PerformanceProbe
extends RefCounted

# Fixed allocation, sorted twice per second, no work at all until enabled.
const WINDOW := 240
var _frames := PackedFloat32Array()
var _cursor := 0
var _last_us := 0
var _next_refresh_us := 0
var _peak_ms := 0.0
var _peak: Dictionary = {}

const PHASE_LABELS := {
	"reap": "Recoger tareas", "unload": "Descargar", "scan": "Buscar teselas", "sync extras": "Extras urgentes",
	"sync decode+meshes": "Malla urgente", "sync collision": "Colisión urgente", "LOD+critical collision": "LOD/colisión o props próximos",
	"collider": "Colisión", "one mesh category": "Montaje de malla", "mount base": "Añadir tesela", "canopy": "Vegetación",
	"editor props": "Objetos colocados", "editor prop resnap": "Objetos y fachadas manuales",
	"facades+occlusion+POI": "Fachadas/oclusión/POI", "dispatch+overview mask": "Colas/horizonte",
}


func reset_clock() -> void:
	_last_us = 0


func observe(manager: WorldManager) -> void:
	var now := Time.get_ticks_usec()
	if _last_us > 0:
		var interval_ms := (now - _last_us) / 1000.0
		if _frames.size() < WINDOW:
			_frames.push_back(interval_ms)
		else:
			_frames[_cursor] = interval_ms
			_cursor = (_cursor + 1) % WINDOW
		if interval_ms >= _peak_ms:
			_peak_ms = interval_ms
			_peak = manager.get_stream_debug()
	_last_us = now


func refresh_if_due(manager: WorldManager, viewport: Viewport) -> String:
	var now := Time.get_ticks_usec()
	if _frames.is_empty() or now < _next_refresh_us:
		return ""
	_next_refresh_us = now + 500000
	var ordered := _frames.duplicate()
	ordered.sort()
	var slow := 0
	for sample in ordered:
		if sample > 33.33:
			slow += 1
	var stats := manager.get_stream_debug()
	var peak_parts: Dictionary = _peak.get("parts", {})
	var dominant := ""
	var dominant_ms := 0.0
	var stream_total := 0.0
	for phase: String in peak_parts:
		var ms: float = peak_parts[phase]
		stream_total += ms
		if ms > dominant_ms:
			dominant_ms = ms
			dominant = phase
	var stream_note := "Streaming CPU %.1f ms" % stream_total
	if not dominant.is_empty():
		stream_note += "; %s %.1f ms" % [PHASE_LABELS.get(dominant, dominant), dominant_ms]
		var targets: Dictionary = _peak.get("targets", {})
		if targets.has(dominant):
			stream_note += " en %s" % targets[dominant]
	var window := "Cuadro real · p50 %.1f / p95 %.1f / p99 %.1f ms · %d >33 ms de %d" % [ordered[ceili(ordered.size()*0.50)-1], ordered[ceili(ordered.size()*0.95)-1], ordered[ceili(ordered.size()*0.99)-1], slow, ordered.size()]
	var assembly: String = stats.assembling
	if stats.assembly_stage >= 0:
		assembly += " (%s)" % ["terreno", "edificios", "calles", "peatonal", "integración"][stats.assembly_stage]
	var stream := "Tesela %s · %d activas · %d por cargar · IO %d activo/%d listo · montaje %s · decoración %d activa/%d lista" % [stats.tile, stats.active, stats.candidates, stats.io_running, stats.io_ready, assembly, stats.deco_running, stats.deco_ready]
	var peak := "Pico desde activar: %.1f ms · cámara %s · %s" % [_peak_ms, _peak.get("tile", "-"), stream_note]
	var ram := "RAM del motor %s · RSS proceso %s · vídeo reportado %s" % [_mib(int(Performance.get_monitor(Performance.MEMORY_STATIC))), _mib(_read_linux_rss()), _mib(int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)))]
	var render := "3D %.0f%% · %s · física registrada %.1f ms" % [viewport.scaling_3d_scale * 100.0, RenderingServer.get_current_rendering_method(), Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0]
	return "\n".join([window, stream, peak, ram, render])


func _mib(bytes: int) -> String:
	return "%.0f MiB" % (bytes / 1048576.0) if bytes > 0 else "N/D"


func _read_linux_rss() -> int:
	if OS.get_name() != "Linux":
		return 0
	var source := FileAccess.open("/proc/self/status", FileAccess.READ)
	if source == null:
		return 0
	while not source.eof_reached():
		var line := source.get_line()
		if line.begins_with("VmRSS:"):
			return line.trim_prefix("VmRSS:").strip_edges().get_slice(" ", 0).to_int() * 1024
	return 0
