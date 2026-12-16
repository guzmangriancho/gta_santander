extends SceneTree
## Check that the water and aligned backdrop wire up in both graphics tiers.

func _initialize() -> void:
	call_deferred("_run")
func _run() -> void:
	var failed:=0
	for lite in [true,false]:
		var w:=WorldManager.new()
		root.add_child(w)
		w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"),0,lite)
		var sea := w._overview._sea_mi
		var m:=sea.material_override as ShaderMaterial
		var b:=w._overview.get_node("BahiaSouthBackdropVisualOnly") as MeshInstance3D
		var mat:=b.mesh.surface_get_material(0) as StandardMaterial3D
		var uv:PackedVector2Array=b.mesh.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV]
		var water_ok: bool = (m != null and m.get_shader_parameter("use_water_slopes") == true
			and m.get_shader_parameter("water_lite") == lite
			and m.get_shader_parameter("foam_enabled") == (not lite))
		var texture_ok := (uv.size() == 419 * 221 and uv[0] == Vector2.ZERO
			and uv[-1] == Vector2.ONE and mat.albedo_texture != null)
		var ok := water_ok and texture_ok
		print("BAY MODE ",lite," UV count ",uv.size()," texture ",mat.albedo_texture.get_size()," check ",ok)
		if not ok:failed+=1
		w.queue_free();await process_frame
	quit(failed)
