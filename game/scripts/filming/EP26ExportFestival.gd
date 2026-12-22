extends "res://scripts/filming/EP26PlazaFiesta.gd"
## GLB interchange, rest-state geometry. Runtime wind/rocket and confetti are in EP26PlazaFiesta.
func save_exchange(root_node:Node3D, output:String) -> void:
	var doc:=GLTFDocument.new();var st:=GLTFState.new()
	var er:=doc.append_from_scene(root_node,st)
	if er==OK:er=doc.write_to_filesystem(st,output)
	if er!=OK:push_error("Festival export failed: "+output+" "+str(er))

func run() -> void:
	var out_dir:=OS.get_environment("FIESTA_EXPORT")
	if out_dir.is_empty():quit(3);return
	DirAccess.make_dir_recursive_absolute(out_dir)
	var decor:=node(root,"Fiesta_Provisional_Escenografia",Vector3.ZERO);setpiece=decor
	make_festival_decor();dress_motion(0.)
	for f:Array in peñas:
		var parent:Node3D=f[5];var inst:=parent.get_child(1) as MeshInstance3D;var m:ImmediateMesh=f[0]
		var baked:=ArrayMesh.new()
		for i in range(m.get_surface_count()):
			var ar:=m.surface_get_arrays(i)
			baked.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,ar);baked.surface_set_material(i,m.surface_get_material(i))
		inst.mesh=baked
	save_exchange(decor,out_dir.path_join("fiesta-plaza-decoracion.glb"))
	var props:=node(root,"Objetos_Fiesta",Vector3.ZERO);setpiece=props
	make_celebration()
	launch_body.reparent(root);launch_body.transform=Transform3D.IDENTITY
	save_exchange(launch_body,out_dir.path_join("cohete-ficticio.glb"))
	var cloth:=node(root,"Panueluco_Azul",Vector3.ZERO)
	var col:=textile("2464b8")
	triangle(col,cloth,PackedVector3Array([Vector3(-.177,.315,-.108),Vector3(.173,.315,-.108),Vector3(-.015,0.,-.164)]))
	triangle(col,cloth,PackedVector3Array([Vector3(.165,.30,.107),Vector3(-.159,.30,.107),Vector3(.014,.065,.160)]))
	save_exchange(cloth,out_dir.path_join("panueluco-azul-provisional.glb"));quit()
