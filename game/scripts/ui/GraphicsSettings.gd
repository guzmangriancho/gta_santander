class_name GraphicsSettings
extends RefCounted

const SAVE_PATH := "user://graphics.cfg"
const FIELDS := ["distance", "scale", "shadows", "textures", "terrain"]
const OPTIONS := {
	"distance": ["Equilibrada", "Corta", "Lejana"],
	"scale": ["100 % (nativa)", "85 %", "70 %", "55 %"],
	"shadows": ["Altas", "Bajas", "Desactivadas"],
	"textures": ["Originales", "Hasta 512 px", "Hasta 256 px"],
	"terrain": ["Detallado", "Simplificado"],
}
const PROFILES := [[0, 0, 0, 0, 0], [1, 2, 1, 1, 1], [2, 0, 0, 0, 0]]
const SCALES := [1.0, 0.85, 0.70, 0.55]
const TEX_LIMITS := [0, 512, 256]

var values: Array = PROFILES[0].duplicate()


static func load_saved() -> GraphicsSettings:
	var settings := GraphicsSettings.new()
	var config := ConfigFile.new()
	if config.load(SAVE_PATH) == OK:
		for i in FIELDS.size():
			var key: String = FIELDS[i]
			var saved: Variant = config.get_value("graphics", key, 0)
			if saved is int:
				settings.values[i] = clampi(saved, 0, OPTIONS[key].size() - 1)
	# A reproducible launch override; it never changes the saved choices.
	for arg in OS.get_cmdline_user_args():
		if arg == "--graphics=low":
			settings.select_profile(1)
		elif arg == "--graphics=balanced":
			settings.select_profile(0)
	return settings


func select_profile(index: int) -> void:
	values = PROFILES[clampi(index, 0, PROFILES.size() - 1)].duplicate()


func save() -> Error:
	var config := ConfigFile.new()
	for i in FIELDS.size():
		config.set_value("graphics", FIELDS[i], values[i])
	return config.save(SAVE_PATH)


func texture_max_size() -> int:
	return TEX_LIMITS[values[3]]
