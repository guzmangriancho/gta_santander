extends SceneTree
var errors: int = 0
func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok: errors += 1
func _initialize() -> void:
	var asphalt := StandardMaterial3D.new()
	asphalt.albedo_texture = ImageTexture.create_from_image(Image.create_empty(4,4,false,Image.FORMAT_RGB8))
	var positions := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var tri_indices := PackedInt32Array()
	for c in [Color(.20,.21,.24), Color(.26,.27,.30), Color(.28,.24,.34), Color(.225,.23,.245), Color(.24,.245,.255), Color(.42,.36,.28), Color(.15,.16,.18), Color(.33,.335,.34)]:
		var j := positions.size()
		positions.append_array(PackedVector3Array([Vector3(j,0,0),Vector3(j,0,1),Vector3(j+1,0,0)]))
		normals.append_array(PackedVector3Array([Vector3.UP,Vector3.UP,Vector3.UP]))
		colors.append_array(PackedColorArray([c,c,c]))
		tri_indices.append_array(PackedInt32Array([j,j+1,j+2]))
	var material_data := {"verts":positions, "norms":normals, "cols":colors, "indices":tri_indices}
	var result := WorldDataLoader.build_roads_meshes_from_raw({"major":material_data}, asphalt, null, null)
	var major: ArrayMesh = result.major
	check(major.get_surface_count() == 2, "textured asphalt and preserved flat details")
	if major.get_surface_count() != 2: quit(1); return
	check(major.surface_get_material(1) == asphalt, "normal and tunnel decks share the exact asphalt resource")
	var applied: PackedInt32Array = major.surface_get_arrays(1)[Mesh.ARRAY_INDEX]
	var flat: PackedInt32Array = major.surface_get_arrays(0)[Mesh.ARRAY_INDEX]
	check(applied == tri_indices.slice(0,15), "five known asphalt palettes are assigned unchanged triangles")
	check(flat == tri_indices.slice(15), "dirt, skirts and hard shoulder remain flat/native")
	quit(1 if errors else 0)
