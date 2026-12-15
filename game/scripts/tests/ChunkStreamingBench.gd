extends SceneTree
## Same world data, settings, fixed focus path and real-time clock in both revisions.

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"), 512, true)
	w.apply_quality_preset(WorldRoot.QUALITY_PRESETS[1])
	if "--profile-phases" in OS.get_cmdline_user_args() and "stream_debug" in w:
		w.stream_debug = true
	var route := [Vector3(68.5, 4.0, 16.1), Vector3(-1058.0, 20.0, -250.0), Vector3(-2160.0, 25.0, 50.0), Vector3(-3255.0, 25.0, -320.0)]
	w.update_streaming(route[0], true, Vector3.ZERO, Vector2.ZERO, true)
	var t0 := Time.get_ticks_msec()
	while w.get_pending_work() > 0 and Time.get_ticks_msec() - t0 < 35000:
		await process_frame
		w.update_streaming(route[0])
	if w.get_pending_work() > 0:
		push_error("Starting district did not settle")
		quit(2)
		return
	var frame_ms: Array[float] = []
	var work_ms: Array[float] = []
	var high: Array[Dictionary] = []
	var crossed: Dictionary = {}
	var unsafe := 0
	for i in range(route.size() - 1):
		var a: Vector3 = route[i]
		var b: Vector3 = route[i + 1]
		var dir := (b - a).normalized()
		var n := ceili(a.distance_to(b) / 5.0)
		for j in range(1, n + 1):
			var pt := a.lerp(b, float(j) / float(n))
			var frame := Time.get_ticks_usec()
			w.update_streaming(pt, false, dir * 22.0, Vector2(dir.x, dir.z))
			var work := (Time.get_ticks_usec() - frame) / 1000.0
			var key: Vector2i = w._last_cam_chunk
			crossed[key] = true
			if w._chunk_metas.has(key):
				var ch: WorldChunk = w._loaded_chunks.get(key)
				if ch == null or not ch.is_collisions_complete():
					unsafe += 1
			await process_frame
			var full := (Time.get_ticks_usec() - frame) / 1000.0
			work_ms.append(work)
			frame_ms.append(full)
			if full >= 33.33:
				var phase: Dictionary = w.call("get_stream_debug") if "--profile-phases" in OS.get_cmdline_user_args() and w.has_method("get_stream_debug") else {}
				high.append({"ms":full,"session_ms":work,"chunk":str(key),"phase":phase})
	var t_end := Time.get_ticks_msec()
	while w.get_pending_work() > 0 and Time.get_ticks_msec() - t_end < 25000:
		await process_frame
		w.update_streaming(route[-1])
	high.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.ms > b.ms)
	print("STREAM_BENCH ", JSON.stringify({"frames":frame_ms.size(),"chunks":crossed.size(),"unsafe":unsafe,"frame":_summary(frame_ms),"work":_summary(work_ms),"worst":high.slice(0, 5),"pending_at_end":w.get_pending_work(),"renderer":RenderingServer.get_video_adapter_name()}))
	quit(0 if unsafe == 0 and w.get_pending_work() == 0 else 3)


func _summary(values: Array[float]) -> Dictionary:
	values.sort()
	var result := {"p50":values[ceili(values.size()*0.50)-1], "p95":values[ceili(values.size()*0.95)-1], "p99":values[ceili(values.size()*0.99)-1], "max":values[-1], "over16":0,"over33":0,"over50":0}
	for value in values:
		if value > 16.67:
			result.over16 += 1
		if value > 33.33:
			result.over33 += 1
		if value > 50.0:
			result.over50 += 1
	return result
