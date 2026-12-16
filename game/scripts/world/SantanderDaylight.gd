extends RefCounted
## The game and postcard share these daylight settings. Capture tools do not paint the sky separately.

const DAYLIGHT_SHADER := preload("res://shaders/santander_daylight.gdshader")
const SUN_ROTATION := Vector3(-44.0, -36.0, 0.0)
const SUN_ENERGY := 1.08
const SUN_COLOR := Color(1.0, 0.975, 0.935)

static func make_environment() -> Environment:
	var material := ShaderMaterial.new()
	material.shader = DAYLIGHT_SHADER
	var sky := Sky.new()
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	sky.sky_material = material

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.69, 0.76, 0.85)
	env.ambient_light_sky_contribution = 0.24
	env.ambient_light_energy = 0.44
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 0.92
	env.fog_enabled = true
	env.fog_light_color = Color(0.71, 0.81, 0.88)
	env.fog_density = 0.000030
	env.fog_sky_affect = 0.0
	return env
