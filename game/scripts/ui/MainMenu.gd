extends Control

## Main menu + loading screen for GTA Santander.
## The world scene is loaded/instantiated behind an opaque loading screen and only
## revealed once the spawn area has physics. Far detail streams afterward.

const WORLD_SCENE := "res://scenes/world/WorldRoot.tscn"
const MIN_LOADING_S := 2.0
const STABLE_FRAMES := 3
const TIMEOUT_S := 120.0
const ACCENT := Color(0.86, 0.13, 0.17)  # rojo Cantabria
const TIPS: Array[String] = [
	"Pulsa M para abrir el mapa. Clic derecho para teletransportarte.",
	"Tab activa el modo espectador: Espacio sube, Ctrl baja.",
	"F para subir o bajar del coche.",
	"H muestra u oculta la información de depuración.",
	"Teclas 1-0: viaja a los lugares más emblemáticos de Santander.",
	"R trae el coche hasta ti si lo has perdido.",
]

var _bg: TextureRect
var _menu: Control
var _loading: Control
var _graphics_panel: Control
var _graphics_summary: Label
var _graphics := GraphicsSettings.load_saved()
var _graphics_options: Array[OptionButton] = []
var _graphics_error: Label
var _credits: Label
var _previous_disable_3d := false
var _bar_fill: ColorRect
var _bar_back: ColorRect
var _status: Label
var _tip: Label
var _cover: CanvasLayer
var _title_font: SystemFont
var _t := 0.0

var _world: Node
var _phase := 0  # 0 menu, 1 loading resource, 2 streaming, 3 done, 4 error
var _load_start_ms := 0
var _stable := 0
var _progress := 0.0
var _tip_idx := 0
var _tip_t := 0.0
var _saved_input: Dictionary = {}


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_title_font = SystemFont.new()
	_title_font.font_names = PackedStringArray(["Bebas Neue", "Impact", "Arial Black", "Segoe UI Black"])
	_title_font.font_weight = 900

	# The whole UI lives in a high CanvasLayer so it can cover the world while it loads.
	_cover = CanvasLayer.new()
	_cover.layer = 100
	add_child(_cover)
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_cover.add_child(root)

	var base := ColorRect.new()
	base.color = Color(0.03, 0.05, 0.08)
	base.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(base)

	_bg = TextureRect.new()
	_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg.modulate = Color(1, 1, 1, 0.55)
	_bg.pivot_offset = get_viewport_rect().size * 0.5
	var img := Image.load_from_file(WorldDataLoader.resolve_repo_path("data/processed/world/map/map_base.png"))
	if img != null:
		_bg.texture = ImageTexture.create_from_image(img)
	root.add_child(_bg)

	var vignette := ColorRect.new()
	vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sh := Shader.new()
	sh.code = """
shader_type canvas_item;
void fragment() {
	vec2 uv = UV - vec2(0.5);
	float v = smoothstep(0.25, 0.85, length(uv * vec2(1.25, 1.0)));
	float left = smoothstep(0.75, 0.0, UV.x) * 0.55;
	COLOR = vec4(0.02, 0.03, 0.05, clamp(v * 0.9 + left, 0.0, 0.95));
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	vignette.material = mat
	root.add_child(vignette)

	_menu = _build_menu()
	root.add_child(_menu)
	_graphics_panel = _build_graphics()
	_graphics_panel.hide()
	root.add_child(_graphics_panel)
	_loading = _build_loading()
	_loading.visible = false
	root.add_child(_loading)

	_credits = _label("Datos: © OpenStreetMap · Catastro · IGN", 12, Color(1, 1, 1, 0.35))
	_credits.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_credits.offset_left = -400
	_credits.offset_top = -36
	_credits.offset_right = -24
	_credits.offset_bottom = -14
	_credits.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(_credits)


# ------------------------------------------------------------------ UI builders

func _label(text: String, size: int, col: Color, font: Font = null) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if font != null:
		l.add_theme_font_override("font", font)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _title_block(scale: float) -> VBoxContainer:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", int(-18 * scale))
	var gta := _label("GTA", int(118 * scale), Color(1, 1, 1), _title_font)
	gta.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	gta.add_theme_constant_override("outline_size", int(10 * scale))
	box.add_child(gta)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", int(14 * scale))
	var stripe := ColorRect.new()
	stripe.color = ACCENT
	stripe.custom_minimum_size = Vector2(10 * scale, 0)
	row.add_child(stripe)
	var city := _label("SANTANDER", int(64 * scale), ACCENT.lerp(Color.WHITE, 0.08), _title_font)
	city.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	city.add_theme_constant_override("outline_size", int(8 * scale))
	row.add_child(city)
	box.add_child(row)
	return box


func _build_menu() -> Control:
	var m := Control.new()
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var col := VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_CENTER_LEFT)
	col.offset_left = 110
	col.offset_top = -230
	col.offset_bottom = 230
	col.offset_right = 700
	col.add_theme_constant_override("separation", 10)
	m.add_child(col)
	col.add_child(_title_block(1.0))
	var sub := _label("CANTABRIA  ·  ESCALA 1:1", 16, Color(1, 1, 1, 0.6))
	col.add_child(sub)
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 48)
	col.add_child(spacer)
	col.add_child(_menu_button("JUGAR", _on_play))
	col.add_child(_menu_button("GRÁFICOS", _open_graphics))
	_graphics_summary = _label("", 15, Color(1, 1, 1, 0.72))
	col.add_child(_graphics_summary)
	_update_graphics_summary()
	col.add_child(_menu_button("SALIR", func(): get_tree().quit()))
	return m


func _build_graphics() -> Control:
	var overlay := ScrollContainer.new()
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var centered := CenterContainer.new()
	centered.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	centered.size_flags_vertical = Control.SIZE_EXPAND_FILL
	overlay.add_child(centered)
	var panel := PanelContainer.new()
	var box := StyleBoxFlat.new()
	box.bg_color = Color(0.04, 0.06, 0.10, 0.98)
	box.set_corner_radius_all(8)
	box.content_margin_left = 32
	box.content_margin_right = 32
	box.content_margin_top = 24
	box.content_margin_bottom = 24
	panel.add_theme_stylebox_override("panel", box)
	centered.add_child(panel)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	panel.add_child(col)
	col.add_child(_label("Gráficos", 30, Color.WHITE, _title_font))
	var profiles := HBoxContainer.new()
	profiles.add_theme_constant_override("separation", 8)
	col.add_child(profiles)
	for i in [0, 1, 2]:
		var button := Button.new()
		button.text = ["Equilibrado", "Gráfica integrada", "Lejano"][i]
		button.pressed.connect(_choose_profile.bind(i))
		profiles.add_child(button)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 20)
	grid.add_theme_constant_override("v_separation", 8)
	col.add_child(grid)
	for i in GraphicsSettings.FIELDS.size():
		var title: String = ["Distancia de detalle", "Resolución 3D", "Sombras", "Texturas de biblioteca", "Material del terreno"][i]
		grid.add_child(_label(title, 16, Color.WHITE))
		var option := OptionButton.new()
		option.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		option.custom_minimum_size.y = 36
		for text: String in GraphicsSettings.OPTIONS[GraphicsSettings.FIELDS[i]]:
			option.add_item(text)
		_graphics_options.append(option)
		grid.add_child(option)
	var info := _label("La distancia recorta el detalle, no el horizonte. El material simplificado reduce detalle de costa, césped y espuma. El límite de texturas no afecta a los modelos GLB ni a las máscaras del terreno.", 14, Color(1, 1, 1, 0.68))
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	info.custom_minimum_size.x = 380.0
	col.add_child(info)
	_graphics_error = _label("", 14, Color.SALMON)
	col.add_child(_graphics_error)
	var actions := HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_END
	actions.add_theme_constant_override("separation", 8)
	col.add_child(actions)
	var cancel := Button.new()
	cancel.text = "Cancelar"
	cancel.pressed.connect(_close_graphics)
	actions.add_child(cancel)
	var save := Button.new()
	save.text = "Guardar"
	save.pressed.connect(_save_graphics)
	actions.add_child(save)
	return overlay


func _open_graphics() -> void:
	for i in _graphics_options.size():
		_graphics_options[i].select(_graphics.values[i])
	_graphics_error.text = ""
	_menu.hide()
	_credits.hide()
	_graphics_panel.show()


func _close_graphics() -> void:
	_graphics_panel.hide()
	_credits.show()
	_menu.show()


func _choose_profile(index: int) -> void:
	for i in _graphics_options.size():
		_graphics_options[i].select(GraphicsSettings.PROFILES[index][i])


func _save_graphics() -> void:
	var next := GraphicsSettings.new()
	for i in _graphics_options.size():
		next.values[i] = _graphics_options[i].selected
	if next.save() != OK:
		_graphics_error.text = "No se pudieron guardar los ajustes."
		return
	_graphics = next
	_update_graphics_summary()
	_close_graphics()


func _update_graphics_summary() -> void:
	_graphics_summary.text = "Detalle %s · 3D %s · Sombras %s" % [GraphicsSettings.OPTIONS["distance"][_graphics.values[0]].to_lower(), GraphicsSettings.OPTIONS["scale"][_graphics.values[1]], GraphicsSettings.OPTIONS["shadows"][_graphics.values[2]].to_lower()]


func _menu_button(text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = "  " + text
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.custom_minimum_size = Vector2(320, 54)
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", _title_font)
	b.add_theme_font_size_override("font_size", 30)
	b.add_theme_color_override("font_color", Color(1, 1, 1, 0.82))
	b.add_theme_color_override("font_hover_color", Color(1, 1, 1))
	b.add_theme_color_override("font_pressed_color", Color(1, 1, 1))
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0, 0, 0, 0.0)
	normal.border_color = Color(1, 1, 1, 0.0)
	normal.border_width_left = 4
	normal.content_margin_left = 16
	var hover := normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.03, 0.05, 0.08, 0.6)
	hover.border_color = ACCENT
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", hover)
	b.pressed.connect(cb)
	return b


func _build_loading() -> Control:
	var l := Control.new()
	l.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var title := _title_block(0.55)
	title.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	title.position = Vector2(64, 48)
	l.add_child(title)

	var panel := VBoxContainer.new()
	panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	panel.offset_left = 64
	panel.offset_right = -64
	panel.offset_top = -130
	panel.offset_bottom = -56
	panel.add_theme_constant_override("separation", 12)
	l.add_child(panel)

	_status = _label("Preparando Santander...", 15, Color(1, 1, 1, 0.85))
	panel.add_child(_status)
	_bar_back = ColorRect.new()
	_bar_back.color = Color(1, 1, 1, 0.12)
	_bar_back.custom_minimum_size = Vector2(0, 4)
	panel.add_child(_bar_back)
	_bar_fill = ColorRect.new()
	_bar_fill.color = ACCENT
	_bar_fill.size = Vector2(0, 4)
	_bar_back.add_child(_bar_fill)
	_tip = _label(TIPS[0], 14, Color(1, 1, 1, 0.5))
	panel.add_child(_tip)
	return l


# ------------------------------------------------------------------ flow

func _on_play() -> void:
	if _phase != 0:
		return
	_phase = 1
	_load_start_ms = Time.get_ticks_msec()
	_stable = 0
	_progress = 0.0
	_menu.visible = false
	_loading.visible = true
	_tip_idx = randi() % TIPS.size()
	_tip.text = TIPS[_tip_idx]
	_status.text = "Cargando escena..."
	if ResourceLoader.load_threaded_request(WORLD_SCENE) != OK:
		_fail_loading("No se pudo iniciar la carga del mundo.")


func _process(delta: float) -> void:
	_t += delta
	# Slow cinematic drift of the map background
	if _bg != null:
		_bg.pivot_offset = _bg.size * 0.5
		var s := 1.12 + 0.04 * sin(_t * 0.08)
		_bg.scale = Vector2(s, s)
		_bg.position = Vector2(sin(_t * 0.05) * 30.0, cos(_t * 0.04) * 18.0)

	if _phase == 0 or _phase == 4:
		return
	var load_s := (Time.get_ticks_msec() - _load_start_ms) / 1000.0
	_tip_t += delta
	if _tip_t > 5.0:
		_tip_t = 0.0
		_tip_idx = (_tip_idx + 1) % TIPS.size()
		_tip.text = TIPS[_tip_idx]

	if _phase == 1:
		var prog := []
		var st := ResourceLoader.load_threaded_get_status(WORLD_SCENE, prog)
		if not prog.is_empty():
			_set_progress(0.15 * float(prog[0]))
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			_status.text = "Generando terreno, costa y ciudad..."
			_set_progress(0.18)
			_phase = 2
			_spawn_world.call_deferred()
		elif st == ResourceLoader.THREAD_LOAD_FAILED or st == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			_fail_loading("Error cargando el mundo.")
	elif _phase == 2 and _world != null and _world.is_inside_tree():
		var ready: bool = _world.is_spawn_ready()
		_set_progress(0.95 if ready else 0.55)
		_status.text = "Ultimando detalles..." if ready else "Preparando calles y colisiones de salida..."
		_stable = _stable + 1 if ready else 0
		if _stable >= STABLE_FRAMES and load_s >= MIN_LOADING_S:
			_finish()
		elif load_s > TIMEOUT_S:
			_fail_loading("La zona de salida no está lista. Vuelve al menú y prueba una distancia más corta.")

	_bar_fill.size = Vector2(_bar_back.size.x * _progress, 4)


func _set_progress(p: float) -> void:
	_progress = clampf(maxf(_progress, p), 0.0, 1.0)


func _spawn_world() -> void:
	# Let the loading screen render before the heavy synchronous world init.
	await get_tree().process_frame
	await get_tree().process_frame
	var packed: PackedScene = ResourceLoader.load_threaded_get(WORLD_SCENE)
	if packed == null:
		_fail_loading("Error al abrir la escena del mundo.")
		return
	_previous_disable_3d = get_viewport().disable_3d
	get_viewport().disable_3d = true
	_world = packed.instantiate()
	_world.graphics_settings = _graphics
	_world.progressive_start = true
	get_tree().root.add_child(_world)
	_world.set_loading_input_blocked(true)
	_set_input_enabled(_world, false)


func _fail_loading(message: String) -> void:
	_phase = 4
	_status.text = message
	if is_instance_valid(_world):
		get_viewport().disable_3d = _previous_disable_3d
		_world.queue_free()
		_world = null
	_saved_input.clear()
	var back := Button.new()
	back.text = "Volver al menú"
	back.pressed.connect(func() -> void:
		back.queue_free()
		_loading.hide()
		_menu.show()
		_phase = 0
	)
	_status.get_parent().add_child(back)


func _finish() -> void:
	_phase = 3
	get_viewport().disable_3d = _previous_disable_3d
	_world.set_loading_input_blocked(false)
	_set_progress(1.0)
	_status.text = "¡Listo!"
	_set_input_enabled(_world, true)
	get_tree().current_scene = _world
	var tw := create_tween()
	tw.tween_interval(0.25)
	tw.tween_property(_cover.get_child(0), "modulate:a", 0.0, 0.6)
	tw.tween_callback(queue_free)


## Blocks gameplay input (keys, mouse) on the world while the loading screen is up.
func _set_input_enabled(node: Node, enabled: bool) -> void:
	if enabled:
		for n in _saved_input:
			if is_instance_valid(n):
				var v: Array = _saved_input[n]
				n.set_process_input(v[0])
				n.set_process_unhandled_input(v[1])
				n.set_process_unhandled_key_input(v[2])
		_saved_input.clear()
		return
	_saved_input[node] = [node.is_processing_input(), node.is_processing_unhandled_input(), node.is_processing_unhandled_key_input()]
	node.set_process_input(false)
	node.set_process_unhandled_input(false)
	node.set_process_unhandled_key_input(false)
	for c in node.get_children():
		_set_input_enabled(c, false)
