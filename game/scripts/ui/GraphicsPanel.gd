class_name GraphicsPanel
extends ScrollContainer

signal canceled
signal saved(settings: GraphicsSettings)

var title_font: Font
var in_game := false
var _options: Array[OptionButton] = []
var _error: Label


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var centered := CenterContainer.new()
	centered.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	centered.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(centered)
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
	col.add_child(_label("Gráficos", 30, Color.WHITE, title_font))
	var profiles := HBoxContainer.new()
	profiles.add_theme_constant_override("separation", 8)
	col.add_child(profiles)
	for i in [0, 1, 2]:
		var button := Button.new()
		button.text = ["Equilibrado", "Gráfica integrada", "Lejano"][i]
		button.pressed.connect(select_profile.bind(i))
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
		_options.append(option)
		grid.add_child(option)
	var info := _label("La distancia recorta el detalle, no el horizonte. El material simplificado reduce detalle de costa, césped y espuma. El límite de texturas no afecta a los modelos GLB ni a las máscaras del terreno.", 14, Color(1, 1, 1, 0.68))
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	info.custom_minimum_size.x = 380.0
	if in_game:
		info.text += " Resolución, sombras y distancia cambian al guardar. Texturas y material del terreno se aplican al volver a iniciar el mundo."
	col.add_child(info)
	_error = _label("", 14, Color.SALMON)
	col.add_child(_error)
	var actions := HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_END
	actions.add_theme_constant_override("separation", 8)
	col.add_child(actions)
	var cancel := Button.new()
	cancel.text = "Cancelar"
	cancel.pressed.connect(func(): canceled.emit())
	actions.add_child(cancel)
	var save := Button.new()
	save.text = "Guardar"
	save.pressed.connect(submit)
	actions.add_child(save)



func show_choices(values: Array) -> void:
	for i in _options.size():
		_options[i].select(values[i])
	_error.text = ""
	scroll_vertical = 0
	show()


func select_profile(index: int) -> void:
	for i in _options.size():
		_options[i].select(GraphicsSettings.PROFILES[index][i])


func popup_is_open() -> bool:
	for option in _options:
		if option.get_popup().visible:
			return true
	return false


func submit() -> void:
	var next := GraphicsSettings.new()
	for i in _options.size():
		next.values[i] = _options[i].selected
	if next.save() != OK:
		_error.text = "No se pudieron guardar los ajustes."
		return
	saved.emit(next)


func _label(text: String, size: int, color: Color, font: Font = null) -> Label:
	var result := Label.new()
	result.text = text
	result.add_theme_font_size_override("font_size", size)
	result.add_theme_color_override("font_color", color)
	if font != null:
		result.add_theme_font_override("font", font)
	result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return result
