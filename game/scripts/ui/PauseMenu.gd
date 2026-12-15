class_name PauseMenu
extends CanvasLayer

var world: WorldRoot
var _open := false
var _prev_mouse: Input.MouseMode
var _root: Control
var _card: CenterContainer
var _graphics: GraphicsPanel
var _debug: CheckButton
var _resume_button: Button
var _hint: Label


func _ready() -> void:
	layer = 80
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_root)
	var shade := ColorRect.new()
	shade.color = Color(0.025, 0.04, 0.065, 0.78)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(shade)
	_card = CenterContainer.new()
	_card.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(_card)
	var panel := PanelContainer.new()
	_card.add_child(panel)
	panel.custom_minimum_size.x = 360
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.04, 0.06, 0.10, 0.98)
	style.set_corner_radius_all(8)
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		style.set_content_margin(side, 24.0)
	panel.add_theme_stylebox_override("panel", style)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	panel.add_child(col)
	var title := Label.new()
	title.text = "Pausa"
	title.add_theme_font_size_override("font_size", 34)
	col.add_child(title)
	_resume_button = _button("Continuar", _resume)
	col.add_child(_resume_button)
	col.add_child(_button("Gráficos", _open_graphics))
	_debug = CheckButton.new()
	_debug.text = "Información de rendimiento [H]"
	_debug.toggled.connect(_toggle_debug)
	col.add_child(_debug)
	_hint = Label.new()
	_hint.add_theme_font_size_override("font_size", 14)
	_hint.modulate = Color(0.74, 0.8, 0.89)
	_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(_hint)
	_graphics = GraphicsPanel.new()
	_graphics.in_game = true
	_graphics.canceled.connect(_close_graphics)
	_graphics.saved.connect(_apply_graphics)
	_root.add_child(_graphics)
	_graphics.hide()
	_root.hide()


func _button(label: String, pressed: Callable) -> Button:
	var result := Button.new()
	result.text = label
	result.custom_minimum_size.y = 44
	result.pressed.connect(pressed)
	return result


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo or event.keycode != KEY_ESCAPE:
		return
	if _open:
		if _graphics.visible:
			if _graphics.popup_is_open():
				return
			_close_graphics()
		else:
			_resume()
	elif not get_tree().paused and world != null and not world.is_game_map_open():
		_pause()
	else:
		return
	get_viewport().set_input_as_handled()


func _pause() -> void:
	_prev_mouse = Input.mouse_mode
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_open = true
	_debug.set_pressed_no_signal(world.is_performance_debug_enabled())
	_hint.text = "Texturas o terreno pendientes hasta reiniciar el mundo." if world.has_pending_graphics_reload() else "Esc para continuar"
	_root.show()
	_resume_button.grab_focus()


func _resume() -> void:
	if not _open:
		return
	_close_graphics()
	_root.hide()
	_open = false
	get_tree().paused = false
	Input.mouse_mode = _prev_mouse
	world.reset_performance_frame_clock()


func _open_graphics() -> void:
	_card.hide()
	_graphics.show_choices(world.graphics_options_for_pause())


func _close_graphics() -> void:
	_graphics.hide()
	_card.show()
	_resume_button.grab_focus()


func _apply_graphics(settings: GraphicsSettings) -> void:
	world.apply_graphics_from_pause(settings)
	_hint.text = "Aplicado. Texturas o terreno se actualizarán al reiniciar el mundo." if world.has_pending_graphics_reload() else "Ajustes aplicados."
	_close_graphics()


func _toggle_debug(enabled: bool) -> void:
	world.set_performance_debug(enabled)
