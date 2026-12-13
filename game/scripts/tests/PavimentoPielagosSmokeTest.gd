extends SceneTree
## Verify imported paving data by sampling the runtime atlas as the shader does.
var failed := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failed += 1

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var mat: ShaderMaterial = world._terrain_mat
	var atlas := mat.get_shader_parameter("paving_page_masks") as Texture2DArray
	var index := mat.get_shader_parameter("paving_page_index") as Texture2D
	var origin: Vector2 = mat.get_shader_parameter("paving_grid_origin")
	var cell: float = mat.get_shader_parameter("paving_page_m")
	var mid := world._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
	_check(atlas != null and index != null and cell == 500., "sparse 500 m paving pages initialized")
	if failed > 0:
		quit(1)
		return
	_check(mid.get_shader_parameter("paving_page_masks") == atlas, "terrain LODs share the atlas")
	var directory := "res://pilot_coastal_materials/manzanas-mapa/"
	var metadata: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(directory + "pielagos.json"))
	_check(metadata.pages.size() == 13, "13 mask pages")
	var ids := {}
	var lookup := index.get_image()
	for file: String in metadata.pages:
		var tile := file.get_basename().split("_")
		var color := lookup.get_pixel(int(tile[0]), int(tile[1]))
		var relative := roundi(color.r * 255.) + roundi(color.g * 255.) * 256
		_check(relative > 0 and not ids.has(relative), "unique page " + file)
		ids[relative] = true
		if relative > 0:
			var raw := Image.load_from_file(directory + file)
			raw.convert(Image.FORMAT_R8)
			var imported := (load(directory + file) as Texture2D).get_image()
			imported.convert(Image.FORMAT_R8)
			_check(imported.get_data() == raw.get_data(), "raw atlas bytes " + file)
	for row: Array in [[-10384,83,true],[-10084,-156,true],[-10229,39,false],[-10487,176,false],
		[-10177,1649,true],[-9982,1838,true],[-10173,1900,false],[-10015,1743,false],[-10488,1822,false],[-9591,1367,false]]:
		var grid := (Vector2(row[0], row[1]) - origin) / cell
		var at := lookup.get_pixel(floori(grid.x),floori(grid.y))
		var id := roundi(at.r * 255.) + roundi(at.g * 255.) * 256
		var on := false
		if id > 0:
			var filename := "%02d_%02d.png" % [floori(grid.x), floori(grid.y)]
			var img := (load(directory + filename) as Texture2D).get_image()
			on = img.get_pixel(floori(fposmod(grid.x,1.)*cell)+6,floori(fposmod(grid.y,1.)*cell)+6).r > .5
		_check(on == bool(row[2]), "pavement / protected ground %s" % [row])
	print("PAVIMENTO_PIELAGOS failures=", failed)
	quit(0 if failed == 0 else 1)
