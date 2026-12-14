extends SceneTree
## Check both LODs use the same two-channel atlas and read control locations.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var mat: ShaderMaterial = world._terrain_mat
	var other := world._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
	var atlas := mat.get_shader_parameter("paving_rollout_atlas") as Texture2DArray
	var index := mat.get_shader_parameter("paving_rollout_index") as Texture2D
	_check(atlas != null and index != null, "atlas and index loaded")
	if failures:
		quit(1)
		return
	_check(other.get_shader_parameter("paving_rollout_enabled") and mat.get_shader_parameter("paving_rollout_enabled")
		and other.get_shader_parameter("paving_rollout_atlas") == atlas
		and other.get_shader_parameter("paving_rollout_index") == index, "same masks on both terrain LODs")
	_check(atlas.get_layers() <= 256 and atlas.get_width() == 548 and atlas.get_height() == 548,
		"packed atlas within 256 array layers")
	_check(world._road_mat.albedo_texture == mat.get_shader_parameter("paving_road_tex")
		and world._road_mat.albedo_texture == other.get_shader_parameter("paving_road_tex"), "native road albedo used for distant roads")
	_check(not mat.get_shader_parameter("centro_paving") and not other.get_shader_parameter("centro_paving")
		and not mat.get_shader_parameter("paving_pages_enabled") and not other.get_shader_parameter("paving_pages_enabled"),
		"only the unified atlas is active")
	if ResourceLoader.exists("res://pilot_coastal_materials/pavimento-mapa/physical.tres"):
		_check(mat.get_shader_parameter("physical_sidewalks") and other.get_shader_parameter("physical_sidewalks"),
			"both terrain LODs suppress painterly sidewalk; atlas is only fallback asphalt")
	var origin: Vector2 = mat.get_shader_parameter("paving_rollout_origin")
	var lookup := index.get_image()
	var images := {}
	for point: Array in [
		[-1420,-190,true,false,"Santander hard frontage"],
		[-1660,-94,false,false,"Santander garden"],
		[-1540,-190,false,true,"Santander road"],
		[-640,-1330,true,false,"north Santander courtyard"],
		[-848,-946,false,false,"north Santander green belt"],
		[-10494,1815,true,false,"Condes island paving"],
		[-10527,1833,false,true,"Condes west roadway"],
		[-10481,1797,false,true,"Condes east roadway"],
		[-10112,1880,false,false,"Mortera retained grass"],
		[4430,1820,false,false,"Somo coastal holdout"],
		[2000,2370,false,false,"bay water"],
		[355,-17,false,false,"Molnedo west basin"],
		[505,-12,false,false,"Molnedo central basin"],
		[752,-34,false,false,"Molnedo northeast basin"],
	]:
		var pos := (Vector2(point[0]+.5,point[1]+.5) - origin) / 125.
		var value := Color(0., 0., 0.)
		var cell := Vector2i(floori(pos.x),floori(pos.y))
		if Rect2i(Vector2i.ZERO,lookup.get_size()).has_point(cell):
			var bits := lookup.get_pixelv(cell)
			var id := roundi(bits.r*255.)+256*roundi(bits.g*255.)-1
			if id >= 0:
				var layer := id / 16
				if not images.has(layer):
					images[layer]=atlas.get_layer_data(layer)
				if images[layer] == null:
					_check(false,"Cannot read atlas texels. Run with a graphics renderer, not --headless.")
					quit(1)
					return
				var pixel := Vector2i(id%4,(id%16)/4)*137
				pixel+=Vector2i(floori(fposmod(pos.x,1.)*125.),floori(fposmod(pos.y,1.)*125.))+Vector2i(6,6)
				value=(images[layer] as Image).get_pixelv(pixel)
		_check((value.r>.5)==point[2] and (value.g>.5)==point[3],"%s %s" % [point[4],value])
	print("PAVIMENTO_MAPA failures=", failures, "; atlas layers=", atlas.get_layers())
	quit(0 if failures==0 else 1)
