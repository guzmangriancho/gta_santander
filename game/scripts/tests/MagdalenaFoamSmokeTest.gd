extends SceneTree
## Scope and sea-level sanity check. Render checks are done with matched cameras.

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var sea := wm._overview._sea_mi
	var mat := sea.material_override as ShaderMaterial
	var ok := mat != null and is_zero_approx(sea.position.y)
	print("sea assigned: ",mat != null," altitude: ",sea.position.y)
	if ok:
		var tex := mat.get_shader_parameter("shore_atlas") as Texture2D
		ok = tex != null and mat.get_shader_parameter("foam_enabled") == true
		if tex != null:
			var img := tex.get_image()
			print("atlas: ",img.get_size()," distant and inland: ",_mask(img,Vector2(2600,-1050))," ",_mask(img,Vector2(2540,-650)))
			ok = ok and img.get_size() == Vector2i(1980,1900)
			ok = ok and _mask(img, Vector2(2600,-1050)) == 0.0
			ok = ok and _mask(img, Vector2(2540,-650)) == 0.0
			var shore := false
			for z in range(-1015,-989):
				shore = shore or _mask(img,Vector2(2570,z)) > .8
			print("shore mask present: ",shore)
			ok = ok and shore
	print("MAGDALENA_FOAM failures=",0 if ok else 1)
	quit(0 if ok else 1)

func _mask(img: Image, p: Vector2) -> float:
	var uv := Vector2i((p-Vector2(2100,-1280))*2.0)
	return img.get_pixelv(uv).g
