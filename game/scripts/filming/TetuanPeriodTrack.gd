extends RefCounted
## Explicit scene dressing only. Call mount() from the historical shot scene,
## never from Main/WorldManager. Leaving the scene or calling queue_free()
## removes the rails. Native world and pedestrian collision stay in place.
const REL := "../../../fuentes_assets/santander_stories/tetuan/via_pombo"

static func mount(stage: Node3D) -> Node3D:
	var world := WorldDataLoader.resolve_repo_path("data/processed/world")
	var path := world.path_join(REL).simplify_path()
	var spec: Dictionary = WorldDataLoader.load_json(path + ".json")
	if not spec.has("origin_xz"):
		push_error("Falta el ancla de vía de Tetuán")
		return null
	var origin: Array = spec["origin_xz"]
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path + ".glb", state) != OK:
		push_error("Falta el decorado de vía de Tetuán")
		return null
	var rails := doc.generate_scene(state) as Node3D
	if rails == null:
		return null
	rails.name = "TetuanPeriodTrack"
	stage.add_child(rails)
	rails.position = Vector3(float(origin[0]), 0., float(origin[1]))
	return rails
