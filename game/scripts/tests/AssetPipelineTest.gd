extends Node3D

## Escena temporal aislada para validar el pipeline completo de assets/
## sin escribir ni ensuciar assets/mapa/zonas/.
## Ejecuta 6 comprobaciones automaticas al iniciar + soporte interactivo F5 / F6 / K.
##
## INVOCACION: es una ESCENA, no un script SceneTree:
##   xvfb-run godot --path game --rendering-method gl_compatibility res://scenes/tests/AssetPipelineTest.tscn
## Con --headless el renderer "dummy" no conserva los transforms del MultiMesh
## (set/get_instance_transform devuelve identidad), asi que la comprobacion 4
## se marca SKIP; el resto corren igual. Fuera del editor la escena sale sola
## con codigo de salida = numero de fallos.

const TMP_DIR := "user://asset_pipeline_validation_tmp"
const RAMP_SLOPE := 0.08

var _catalog: AssetCatalog
var _interpreter: ZoneMapInterpreter
var _overlay: ZoneOverlayRenderer
var _facades_by_id: Dictionary = {}
var _wall_face_id: String = ""
var _inspected: Dictionary = {}
var _inspector_active: bool = true
var _check_summary: Array[String] = []
var _last_reload_ms: float = 0.0

var _cam: Camera3D
var _yaw: float = -0.35
var _pitch: float = -0.22
var _hud_label: Label
var _insp_label: Label
var _gizmo_root: Node3D


func _ready() -> void:
	_setup_env_and_ui()
	_build_test_stage_geometry()
	_catalog = AssetCatalog.new()
	_catalog.ensure_loaded()
	_interpreter = ZoneMapInterpreter.new()
	_overlay = ZoneOverlayRenderer.new()
	_overlay.configure(500.0, false)
	add_child(_overlay)

	_write_temp_validation_zone()
	_run_automated_suite()
	_update_camera_basis()


func _process(delta: float) -> void:
	var move := Vector3.ZERO
	var spd := 6.0 * (2.5 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
	var fwd := -_cam.global_basis.z
	var right := _cam.global_basis.x
	if Input.is_key_pressed(KEY_W):
		move += fwd
	if Input.is_key_pressed(KEY_S):
		move -= fwd
	if Input.is_key_pressed(KEY_D):
		move += right
	if Input.is_key_pressed(KEY_A):
		move -= right
	if Input.is_key_pressed(KEY_E):
		move += Vector3.UP
	if Input.is_key_pressed(KEY_Q):
		move -= Vector3.UP
	if move.length_squared() > 0.0:
		_cam.global_position += move.normalized() * spd * delta

	if _inspector_active:
		_inspect_under_cursor()
	_refresh_ui()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		var mm := event as InputEventMouseMotion
		_yaw -= mm.relative.x * 0.003
		_pitch = clampf(_pitch - mm.relative.y * 0.003, -1.4, 1.4)
		_update_camera_basis()
	elif event is InputEventKey and event.pressed and not event.echo:
		var ek := event as InputEventKey
		if ek.keycode == KEY_F5:
			_reload_temp_zone()
		elif ek.keycode == KEY_F6:
			_inspector_active = not _inspector_active
		elif ek.keycode == KEY_K and not _inspected.is_empty():
			var clip := AssetInspector.build_clipboard_snippet(_inspected)
			DisplayServer.clipboard_set(clip)
			print("AssetPipelineTest [K] Snippet copiado:\n%s" % clip)


func _update_camera_basis() -> void:
	if _cam != null:
		_cam.basis = Basis(Vector3.UP, _yaw) * Basis(Vector3.RIGHT, _pitch)


func _sample_ramp_y(wx: float, _wz: float) -> float:
	return clampf(wx, 0.0, 18.0) * RAMP_SLOPE


func _run_automated_suite() -> void:
	_check_summary.clear()
	var pass_cnt: int = 0
	var fail_cnt: int = 0
	var skip_cnt: int = 0

	# 1. Prueba de IDs estables ante reordenacion de vertices
	var b1 := _make_synthetic_building(0)
	var b2 := _make_synthetic_building(2) # Mismo poligono rotado 2 vertices
	var f1: Dictionary = FacadeBuilder.extract_chunk_facades(b1, Vector2.ZERO)
	var f2: Dictionary = FacadeBuilder.extract_chunk_facades(b2, Vector2.ZERO)
	var keys1: Array = (f1["faces_by_id"] as Dictionary).keys()
	var keys2: Array = (f2["faces_by_id"] as Dictionary).keys()
	keys1.sort()
	keys2.sort()
	var ids_identical: bool = (keys1 == keys2) and not keys1.is_empty()
	_facades_by_id = f1["faces_by_id"] as Dictionary
	for fk in keys1:
		var fdict: Dictionary = _facades_by_id[fk] as Dictionary
		if str(fdict.get("cardinal", "")) == "S":
			_wall_face_id = str(fk)
	if ids_identical and not _wall_face_id.is_empty():
		pass_cnt += 1
		_check_summary.append("[OK] 1. ID estable invariante ante permutacion vertices: %s" % _wall_face_id)
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 1. ID estable no coincide tras permutar vertices")

	# Re-escribimos fachadas.json temporal ya usando el ID estable calculado
	_write_temp_fachadas(_wall_face_id)

	# 2. Primera carga y segunda carga consecutiva (F5) -> 0 duplicados + barandilla en rampa + cenefa + ventana
	var m1: Dictionary = _reload_temp_zone()
	var inst_pass1: int = _overlay.instance_count
	var mm_pass1: int = _overlay.multimesh_group_count
	var surf_pass1: int = _overlay.surface_mesh_count
	var m2: Dictionary = _reload_temp_zone()
	var inst_pass2: int = _overlay.instance_count
	var mm_pass2: int = _overlay.multimesh_group_count

	var mm_root := _overlay.get_node("InstancedModels")
	var post_mm: MultiMeshInstance3D = mm_root.get_node_or_null("MM_camello_barandilla_poste") as MultiMeshInstance3D
	var vano_mm: MultiMeshInstance3D = mm_root.get_node_or_null("MM_camello_barandilla_vano_doble") as MultiMeshInstance3D
	var pretil_mm: MultiMeshInstance3D = mm_root.get_node_or_null("MM_camello_barandilla_pretil_opcional") as MultiMeshInstance3D
	var frame_mm: MultiMeshInstance3D = _overlay.get_node_or_null("ManualFacades/MM_marco_vano_m") as MultiMeshInstance3D

	# Tramo 13,44 m: el descomponedor actual da 1 vano doble (6,72 m) + 2 simples
	# ajustados (2 x 3,36 m) = 4 postes y 3 pretiles (uno por vano).
	var simple_mm: MultiMeshInstance3D = mm_root.get_node_or_null("MM_camello_barandilla_vano_simple") as MultiMeshInstance3D
	var posts_ok: bool = post_mm != null and post_mm.multimesh.instance_count == 4
	var vanos_ok: bool = vano_mm != null and vano_mm.multimesh.instance_count == 1 and simple_mm != null and simple_mm.multimesh.instance_count == 2
	var pretil_ok: bool = pretil_mm != null and pretil_mm.multimesh.instance_count == 3
	var ref_guard_ok: bool = _catalog.is_reference_only_conjunto("camello_barandilla_ejemplo_dos_vanos") and _catalog.resolve_conjunto_spec("camello_barandilla_ejemplo_dos_vanos").is_empty()
	if posts_ok and vanos_ok and pretil_ok and ref_guard_ok:
		pass_cnt += 1
		_check_summary.append("[OK] 2. Barandilla modular en pendiente: 1 vano doble + 2 simples ajustados, 4 postes, 3 pretiles")
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 2. Barandilla counts postes=%s vanos=%s pretil=%s" % [str(post_mm), str(vano_mm), str(pretil_mm)])

	# 3. Cenefa dimensiones reales PNG + repeticion 1 eje
	var cenefa_px := _catalog.get_texture_dimensions("camello_cenefa")
	var cenefa_spec := _catalog.get_material_spec("camello_cenefa")
	if cenefa_px == Vector2i(512, 128) and bool(cenefa_spec.get("repeat_u", false)) and not bool(cenefa_spec.get("repeat_v", true)) and surf_pass1 >= 1:
		pass_cnt += 1
		_check_summary.append("[OK] 3. Cenefa orientada en U (repeat_u=true, repeat_v=false, PNG real %dx%d px)" % [cenefa_px.x, cenefa_px.y])
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 3. Cenefa px=%s spec=%s surfs=%d" % [str(cenefa_px), str(cenefa_spec), surf_pass1])

	# 4. Ventana en centro inferior del vano sobre plano muro + Hot-Reload limpio (0 duplicados)
	var win_ok: bool = frame_mm != null and frame_mm.multimesh.instance_count == 1
	var win_origin := frame_mm.multimesh.get_instance_transform(0).origin if win_ok else Vector3.ZERO
	# Wall center at (8.0, base=0, -2.0) + sill y = ramp(8.0) + 1.35 = 0.64 + 1.35 = 1.99 m
	var expected_sill_y: float = _sample_ramp_y(8.0, -2.0) + 1.35
	var headless_dummy: bool = DisplayServer.get_name() == "headless"
	if headless_dummy:
		# El renderer dummy no conserva los transforms del MultiMesh: validamos el
		# conteo y dejamos la posicion para la corrida con GL (ver cabecera).
		if win_ok:
			_check_summary.append("[SKIP] 4. Ventana: 1 marco instanciado; posicion Y requiere renderer GL (no headless)")
			skip_cnt += 1
		else:
			fail_cnt += 1
			_check_summary.append("[FAIL] 4. Ventana: marco ausente o count != 1")
	elif win_ok and absf(win_origin.y - expected_sill_y) < 0.05:
		pass_cnt += 1
		_check_summary.append("[OK] 4. Ventana anclada en centro inferior vano (Y=%.2f m, plano muro)" % win_origin.y)
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 4. Ventana origin=%s esperado Y=%.2f" % [str(win_origin), expected_sill_y])

	if inst_pass1 == inst_pass2 and mm_pass1 == mm_pass2 and inst_pass1 > 0 and m1.get("rules", 0) == m2.get("rules", -1):
		pass_cnt += 1
		_check_summary.append("[OK] 5. Hot-Reload (F5) x2 sin duplicados (%d inst, %d MM, %.2f ms)" % [inst_pass2, mm_pass2, _last_reload_ms])
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 5. Hot-Reload duplicado %d vs %d" % [inst_pass1, inst_pass2])

	# 6. Round-trip F6 snippet JSON valido
	var sample_hit := {
		"kind": "fachada",
		"face_id": _wall_face_id,
		"is_commercial": false,
		"hit_pos": Vector3(8.0, expected_sill_y, -2.0),
		"chunk_local_xz": Vector2(8.0, -2.0),
	}
	var clip_str := AssetInspector.build_clipboard_snippet(sample_hit)
	var parsed_back: Variant = JSON.parse_string(clip_str)
	if parsed_back is Dictionary and str((parsed_back as Dictionary).get("face_id", "")) == _wall_face_id:
		pass_cnt += 1
		_check_summary.append("[OK] 6. Snippet [F6/K] valido y parseable con face_id estable")
	else:
		fail_cnt += 1
		_check_summary.append("[FAIL] 6. Snippet [F6/K] invalido")

	_draw_opening_gizmo(Vector3(8.0, expected_sill_y, -1.96))
	print("=== ASSET PIPELINE ISOLATED TEST: %d/%d PASS%s ===" % [pass_cnt, pass_cnt + fail_cnt + skip_cnt, (" (+%d SKIP, requiere GL)" % skip_cnt) if skip_cnt > 0 else ""])
	for ln in _check_summary:
		print("  " + ln)
	# Al lanzarla desde el editor (F5) Godot pasa --remote-debugger: ahi se queda
	# interactiva. En cualquier corrida por linea de comandos sale sola con codigo.
	if not "--remote-debugger" in OS.get_cmdline_args():
		_suite_exit_code = fail_cnt
		call_deferred("_quit_when_headless_run")

var _suite_exit_code: int = 0
func _quit_when_headless_run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	get_tree().quit(_suite_exit_code)


func _reload_temp_zone() -> Dictionary:
	var t0 := Time.get_ticks_usec()
	_overlay.clear_overlay()
	var w_idx := {
		"grid_size_x_y": [1, 1],
		"chunk_size_m": 500.0,
		"world_bounds_xz": [-250.0, 250.0, -250.0, 250.0],
	}
	var res := _interpreter.reload_all(w_idx, TMP_DIR)

	var z_base := TMP_DIR.path_join("zonas/test/validacion")
	var layers := {
		"objetos": _read_tmp_items(z_base.path_join("objetos.json")),
		"tramos": _read_tmp_items(z_base.path_join("tramos.json")),
		"superficies": _read_tmp_items(z_base.path_join("superficies.json")),
		"fachadas": _read_tmp_items(z_base.path_join("fachadas.json")),
	}
	var built := _interpreter.build_standalone_overlay(
		layers, _facades_by_id, _catalog, Callable(self, "_sample_ramp_y")
	)
	_overlay.apply_build_result(_catalog, built, Vector2.ZERO)
	_overlay.update_facade_cells(Vector3(8.0, 2.0, 3.0), [], 100)
	_last_reload_ms = float(Time.get_ticks_usec() - t0) / 1000.0
	return res


func _read_tmp_items(path: String) -> Array:
	var d: Variant = WorldDataLoader.load_json(path)
	if d is Dictionary and (d as Dictionary).get("items") is Array:
		return (d as Dictionary)["items"] as Array
	return []


func _write_temp_validation_zone() -> void:
	var base := TMP_DIR.path_join("zonas/test/validacion")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(base))

	_write_json(TMP_DIR.path_join("indice_zonas.json"), {
		"schema_version": 1,
		"zonas": ["test/validacion"],
	})
	_write_json(base.path_join("zona.json"), {"id": "test/validacion", "activa": true})
	_write_json(base.path_join("tramos.json"), {
		"items": [
			{
				"id": "test_barandilla_rampa",
				"conjunto": "barandilla_el_camello",
				"puntos_xz": [[1.0, 1.5], [14.44, 1.5]],
				"snap_to_ground": true,
				"pretil": true,
			}
		]
	})
	_write_json(base.path_join("superficies.json"), {
		"items": [
			{
				"id": "test_cenefa_rampa",
				"material": "camello_cenefa",
				"franja_puntos_xz": [[0.5, 4.0], [14.9, 4.0]],
				"ancho_m": 1.8,
				"repetir_u": true,
				"repetir_v": false,
				"snap_to_ground": true,
				"y_offset": 0.03,
			}
		]
	})
	_write_json(base.path_join("objetos.json"), {
		"items": [
			{
				"id": "test_banco",
				"asset_id": "banco_sardinero_camello",
				"pos_xz": [7.5, 6.2],
				"rot_deg": 180.0,
				"snap_to_ground": true,
			},
			{
				"id": "test_farola",
				"asset_id": "farola_farol_cuadrado",
				"pos_xz": [10.0, 6.2],
				"rot_deg": 180.0,
				"snap_to_ground": true,
			},
		]
	})
	_write_temp_fachadas("edif_TEMP")


func _write_temp_fachadas(face_id: String) -> void:
	var base := TMP_DIR.path_join("zonas/test/validacion")
	_write_json(base.path_join("fachadas.json"), {
		"items": [
			{
				"face_id": face_id,
				"material": "tex_revoco",
				"zocalo_material": "tex_piedra",
				"vanos": [
					{
						"u_m": 0.0,
						"altura_sobre_suelo_m": 1.35,
						"tipo": "m",
						"contraventanas": true,
						"alfeizar": true,
					}
				],
			}
		]
	})


func _write_json(path: String, payload: Variant) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(payload, "  "))
		f.close()


func _make_synthetic_building(vertex_rot: int) -> Dictionary:
	# Poligono 10 x 6 m en sentido horario (+Y arriba): esquina Sur en z = -2.0 (X = 3..13)
	var base_pts: Array = [[3.0, -8.0], [13.0, -8.0], [13.0, -2.0], [3.0, -2.0]]
	var ring: Array = []
	for i in range(4):
		ring.append(base_pts[(i + vertex_rot) % 4])
	return {
		"chunk_center_world_xz": [0.0, 0.0],
		"buildings": [
			{
				"id": "TEST_CAL",
				"ref_catastro": "TEST_CAL",
				"is_commercial": false,
				"base_elevation_m": 0.0,
				"estimated_height_m": 8.0,
				"ground_floor_pois": [],
				"parts": [
					{
						"floors_cleaned": 2,
						"height_m": 8.0,
						"is_ground_or_courtyard": false,
						"base_elevation_m": 0.0,
						"terrain_z_min_m": 0.0,
						"terrain_z_max_m": 1.0,
						"foundation_bottom_y_m": -2.0,
						"outer_ring_local": ring,
					}
				],
			}
		],
	}


func _build_test_stage_geometry() -> void:
	# Rampa 8% de 18 x 10 m (collision layer 1)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var r0 := Vector3(0.0, 0.0, 0.0)
	var r1 := Vector3(18.0, 18.0 * RAMP_SLOPE, 0.0)
	var r2 := Vector3(18.0, 18.0 * RAMP_SLOPE, 9.0)
	var r3 := Vector3(0.0, 0.0, 9.0)
	for v in [r0, r1, r2, r0, r2, r3]:
		st.set_normal(Vector3(0.0, 1.0, 0.0))
		st.add_vertex(v)
	var ramp_mi := MeshInstance3D.new()
	ramp_mi.name = "TestRampMesh"
	ramp_mi.mesh = st.commit()
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(0.32, 0.34, 0.37)
	ramp_mi.material_override = rmat
	ramp_mi.create_trimesh_collision()
	add_child(ramp_mi)

	# Muro Catastro sintetico de 10 x 8 m mirando a +Z en z = -2.0 (collision layer 4)
	var wall_box := BoxMesh.new()
	wall_box.size = Vector3(10.0, 8.0, 6.0)
	var wall_mi := MeshInstance3D.new()
	wall_mi.name = "TestFacadeWall"
	wall_mi.mesh = wall_box
	wall_mi.position = Vector3(8.0, 4.0, -5.0)
	var sb := StaticBody3D.new()
	sb.name = "TestWallCol"
	sb.collision_layer = 4
	var cs := CollisionShape3D.new()
	var bshape := BoxShape3D.new()
	bshape.size = wall_box.size
	cs.shape = bshape
	sb.add_child(cs)
	wall_mi.add_child(sb)
	add_child(wall_mi)

	# Silueta peatonal 1.75 m para calibrar escala
	var ped_mesh := CapsuleMesh.new()
	ped_mesh.radius = 0.25
	ped_mesh.height = 1.75
	var ped_mi := MeshInstance3D.new()
	ped_mi.name = "Pedestrian175ScaleRef"
	ped_mi.mesh = ped_mesh
	ped_mi.position = Vector3(6.2, _sample_ramp_y(6.2, 5.2) + 0.875, 5.2)
	add_child(ped_mi)


func _draw_opening_gizmo(pos: Vector3) -> void:
	if _gizmo_root != null:
		_gizmo_root.queue_free()
	_gizmo_root = Node3D.new()
	_gizmo_root.name = "OpeningPivotGizmo"
	var sph := SphereMesh.new()
	sph.radius = 0.08
	sph.height = 0.16
	var mi := MeshInstance3D.new()
	mi.mesh = sph
	mi.position = pos
	var gmat := StandardMaterial3D.new()
	gmat.albedo_color = Color(1.0, 0.9, 0.1)
	gmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mi.material_override = gmat
	_gizmo_root.add_child(mi)
	add_child(_gizmo_root)


func _inspect_under_cursor() -> void:
	var vp := get_viewport()
	if vp == null or _cam == null:
		return
	var mpos := vp.get_mouse_position()
	var ro := _cam.project_ray_origin(mpos)
	var rd := _cam.project_ray_normal(mpos)
	var q := PhysicsRayQueryParameters3D.create(ro, ro + rd * 120.0, 7)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit.is_empty():
		_inspected = {}
		return
	var hp: Vector3 = hit["position"] as Vector3
	var col_n := str((hit["collider"] as Node).name)
	if col_n == "TestWallCol":
		_inspected = {
			"kind": "fachada",
			"face_id": _wall_face_id,
			"chunk_id": "test",
			"chunk_local_xz": Vector2(hp.x, hp.z),
			"hit_pos": hp,
			"is_commercial": false,
		}
	else:
		_inspected = {
			"kind": "terreno",
			"chunk_id": "test",
			"chunk_local_xz": Vector2(hp.x, hp.z),
			"hit_pos": hp,
		}


func _setup_env_and_ui() -> void:
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45.0, -35.0, 0.0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	add_child(sun)

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky.sky_material = ProceduralSkyMaterial.new()
	env.sky = sky
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	_cam = Camera3D.new()
	_cam.current = true
	_cam.position = Vector3(3.5, 4.2, 11.5)
	add_child(_cam)

	var cl := CanvasLayer.new()
	add_child(cl)
	_hud_label = Label.new()
	_hud_label.position = Vector2(16, 16)
	_hud_label.add_theme_color_override("font_color", Color(0.95, 0.98, 1.0))
	_hud_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_hud_label.add_theme_constant_override("outline_size", 3)
	cl.add_child(_hud_label)

	_insp_label = Label.new()
	_insp_label.position = Vector2(16, 220)
	_insp_label.add_theme_color_override("font_color", Color(1.0, 0.92, 0.55))
	_insp_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_insp_label.add_theme_constant_override("outline_size", 3)
	cl.add_child(_insp_label)


func _refresh_ui() -> void:
	if _hud_label != null:
		var fps := Engine.get_frames_per_second()
		var fms := Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
		_hud_label.text = (
			"PRUEBA AISLADA ASSETS (sin tocar assets/mapa/zonas/) | FPS: %d (%.1f ms)\n"
			+ "[RMB+WASD/QE] Camara | [F5] Hot-Reload (%.2f ms) | [F6] Inspector | [K] Copiar JSON\n\n"
			+ "\n".join(_check_summary)
		) % [fps, fms, _last_reload_ms]

	if _insp_label != null:
		if not _inspector_active or _inspected.is_empty():
			_insp_label.text = ""
		else:
			var hp: Vector3 = _inspected["hit_pos"] as Vector3
			_insp_label.text = "[F6] %s | ID: %s | (x, z)=(%.2f, %.2f) · [K] Copiar" % [
				str(_inspected["kind"]).to_upper(),
				str(_inspected.get("face_id", "suelo_test")),
				hp.x, hp.z,
			]
