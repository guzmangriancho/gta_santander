extends RefCounted
## Only mount inside the isolated modern shaft shot stage. Stage transform is
## independent of the map, with metres and no surveyed geographic origin.
## Do not mount this into WorldManager or the 1900 tunnel shot.
const REL := "../../../fuentes_assets/santander_stories/tetuan/pozo_sardinero"

static func mount(stage: Node3D) -> Node3D:
	var world := WorldDataLoader.resolve_repo_path("data/processed/world")
	var path := world.path_join(REL).simplify_path()
	var spec: Dictionary = WorldDataLoader.load_json(path + ".json")
	if not is_equal_approx(float(spec.get("shaft_inner_diameter_m", 0.0)),10.80):
		push_error("No está el decorado de pozo a escala")
		return null
	var doc:=GLTFDocument.new()
	var state:=GLTFState.new()
	if doc.append_from_file(path + ".glb", state) != OK:
		push_error("No se pudo abrir el decorado de pozo")
		return null
	var shell := doc.generate_scene(state) as Node3D
	if shell == null:
		return null
	shell.name = "TetuanSardineroSet"
	stage.add_child(shell)
	return shell
