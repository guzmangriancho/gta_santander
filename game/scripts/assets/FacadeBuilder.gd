class_name FacadeBuilder
extends RefCounted

## Extractor canonico de fachadas (1:1 con export_agent_guide.py) usando IDs estables
## derivados de referencia catastral + geometria, y montaje con pivote en el centro
## inferior del vano sobre el plano del muro.

const MIN_FACE_WIDTH_M := 1.5
const MIN_NARROW_WALL_WIDTH_M := 0.15
const MIN_FACE_HEIGHT_M := 2.0


static func clean_key(raw: String) -> String:
	return raw.strip_edges().replace(" ", "_").replace("/", "_").replace("\\", "_")


static func q10(val: float) -> int:
	return int(floor(val * 10.0 + 0.5))


static func fnv1a_32(text: String) -> int:
	var h: int = 0x811C9DC5
	var bytes: PackedByteArray = text.to_ascii_buffer()
	for i in range(bytes.size()):
		h = h ^ int(bytes[i])
		h = (h * 0x01000193) & 0xFFFFFFFF
	return h


static func azimuth_deg(nx: float, nz: float) -> int:
	var deg: float = fposmod(rad_to_deg(atan2(nx, -nz)), 360.0)
	return int(floor(deg + 0.5)) % 360


static func cardinal_from_normal(nx: float, nz: float) -> String:
	var deg: float = fposmod(rad_to_deg(atan2(nx, -nz)), 360.0)
	var dirs: PackedStringArray = PackedStringArray(["N", "NE", "E", "SE", "S", "SO", "O", "NO"])
	var idx: int = int(floor((deg + 22.5) / 45.0)) % 8
	return dirs[idx]


static func _dist_pt_to_seg_sq_2d(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
	var vx: float = bx - ax
	var vz: float = bz - az
	var len2: float = vx * vx + vz * vz
	if len2 <= 1e-9:
		return (px - ax) * (px - ax) + (pz - az) * (pz - az)
	var t: float = clampf(((px - ax) * vx + (pz - az) * vz) / len2, 0.0, 1.0)
	var qx: float = ax + t * vx
	var qz: float = az + t * vz
	return (px - qx) * (px - qx) + (pz - qz) * (pz - qz)


## Complete custom landmarks can replace just a few parts of a shared parcel.
const CUSTOM_LANDMARK_PART_IDS := {
	# Estaciones: sustituir únicamente los pabellones y la torre. Las naves
	# y cuerpos contiguos comparten parcela y mantienen su fachada automática.
	"ES.SDGC.BU.4422001VP3131H_part20": true,
	"ES.SDGC.BU.4422001VP3131H_part30": true,
	"ES.SDGC.BU.4422001VP3131H_part38": true,
	"ES.SDGC.BU.4422023VP3131H_part8": true,
	"ES.SDGC.BU.4422023VP3131H_part9": true,
	"ES.SDGC.BU.4422023VP3131H_part10": true,
	# Doctor Madrazo: conservar el cuerpo bajo nativo (part8).
	"ES.SDGC.BU.6030053VP3163A_part1": true,
	"ES.SDGC.BU.6030053VP3163A_part2": true,
	"ES.SDGC.BU.6030053VP3163A_part3": true,
	"ES.SDGC.BU.6030053VP3163A_part4": true,
	"ES.SDGC.BU.6030053VP3163A_part5": true,
	"ES.SDGC.BU.6030053VP3163A_part6": true,
	"ES.SDGC.BU.6030053VP3163A_part7": true,
	# Varadero workshop buildings and the Nave/Edificio Sotoliva.
	"ES.SDGC.BU.4117004VP3141E_part1": true,
	"ES.SDGC.BU.4117001VP3141E_part1": true,
	"ES.SDGC.BU.4117001VP3141E_part2": true,
	"ES.SDGC.BU.4117001VP3141E_part3": true,
	"ES.SDGC.BU.3917501VP3131F_part1": true,
	"ES.SDGC.BU.3917501VP3131F_part2": true,
	"ES.SDGC.BU.3917502VP3131F_part1": true,
	"ES.SDGC.BU.7136401VP3173E_part1": true,
	"ES.SDGC.BU.7136401VP3173E_part2": true,
	"ES.SDGC.BU.4609102VP2140N_part1": true,
	"ES.SDGC.BU.4609102VP2140N_part2": true,
	"ES.SDGC.BU.4609102VP2140N_part3": true,
	"ES.SDGC.BU.4609102VP2140N_part4": true,
	"ES.SDGC.BU.4609102VP2140N_part5": true,
	"ES.SDGC.BU.4609102VP2140N_part6": true,
	"ES.SDGC.BU.4609102VP2140N_part7": true,
	"ES.SDGC.BU.4609102VP2140N_part8": true,
	"ES.SDGC.BU.4609102VP2140N_part9": true,
	"ES.SDGC.BU.4609102VP2140N_part10": true,
	"ES.SDGC.BU.4609102VP2140N_part11": true,
	"ES.SDGC.BU.4609102VP2140N_part12": true,
	"ES.SDGC.BU.4609102VP2140N_part13": true,
	"ES.SDGC.BU.4609102VP2140N_part14": true,
	"ES.SDGC.BU.4609102VP2140N_part15": true,
	"ES.SDGC.BU.4609102VP2140N_part16": true,
	"ES.SDGC.BU.4609102VP2140N_part17": true,
	"ES.SDGC.BU.4609102VP2140N_part18": true,
	"ES.SDGC.BU.4609102VP2140N_part19": true,
	"ES.SDGC.BU.4609102VP2140N_part20": true,
	"ES.SDGC.BU.4609102VP2140N_part21": true,
	"ES.SDGC.BU.4609102VP2140N_part22": true,
	"ES.SDGC.BU.4609102VP2140N_part23": true,
	"ES.SDGC.BU.4609102VP2140N_part24": true,
	"ES.SDGC.BU.4609102VP2140N_part25": true,
	"ES.SDGC.BU.4609102VP2140N_part26": true,
	"ES.SDGC.BU.4609102VP2140N_part27": true,
	"ES.SDGC.BU.4609102VP2140N_part28": true,
	"ES.SDGC.BU.4609102VP2140N_part29": true,
	"ES.SDGC.BU.4609102VP2140N_part30": true,
	"ES.SDGC.BU.4609102VP2140N_part31": true,
	"ES.SDGC.BU.4609102VP2140N_part32": true,
	"ES.SDGC.BU.4609102VP2140N_part33": true,
	"ES.SDGC.BU.4609102VP2140N_part34": true,
	"ES.SDGC.BU.4609102VP2140N_part35": true,
	"ES.SDGC.BU.4609102VP2140N_part36": true,
	"ES.SDGC.BU.4609102VP2140N_part37": true,
	"ES.SDGC.BU.4609102VP2140N_part38": true,
	"ES.SDGC.BU.4609102VP2140N_part39": true,
	"ES.SDGC.BU.4609102VP2140N_part40": true,
	"ES.SDGC.BU.4609102VP2140N_part41": true,
	"ES.SDGC.BU.4609102VP2140N_part42": true,
	"ES.SDGC.BU.4609102VP2140N_part43": true,
	"ES.SDGC.BU.4609102VP2140N_part44": true,
	"ES.SDGC.BU.4609102VP2140N_part45": true,
	"ES.SDGC.BU.4609102VP2140N_part46": true,
	"ES.SDGC.BU.4609102VP2140N_part47": true,
	"ES.SDGC.BU.4609102VP2140N_part48": true,
	"ES.SDGC.BU.4609102VP2140N_part49": true,
	"ES.SDGC.BU.4609102VP2140N_part50": true,
	"ES.SDGC.BU.4609102VP2140N_part51": true,
	"ES.SDGC.BU.4609102VP2140N_part52": true,
	"ES.SDGC.BU.4609102VP2140N_part53": true,
	"ES.SDGC.BU.4609102VP2140N_part54": true,
	"ES.SDGC.BU.4609102VP2140N_part55": true,
	"ES.SDGC.BU.4609102VP2140N_part56": true,
	"ES.SDGC.BU.4609102VP2140N_part57": true,
	"ES.SDGC.BU.4609102VP2140N_part58": true,
	"ES.SDGC.BU.4609102VP2140N_part59": true,
	"ES.SDGC.BU.4609102VP2140N_part60": true,
	"ES.SDGC.BU.4609102VP2140N_part61": true,
	"ES.SDGC.BU.4609102VP2140N_part62": true,
	"ES.SDGC.BU.4609102VP2140N_part63": true,
	"ES.SDGC.BU.4609102VP2140N_part64": true,
	"ES.SDGC.BU.4609102VP2140N_part65": true,
	"ES.SDGC.BU.4609102VP2140N_part66": true,
	"ES.SDGC.BU.4609102VP2140N_part67": true,
	"ES.SDGC.BU.4609102VP2140N_part68": true,
	"ES.SDGC.BU.4609102VP2140N_part69": true,
	"ES.SDGC.BU.4609102VP2140N_part70": true,
	"ES.SDGC.BU.4609102VP2140N_part71": true,
	"ES.SDGC.BU.4609102VP2140N_part72": true,
	"ES.SDGC.BU.4609102VP2140N_part73": true,
	"ES.SDGC.BU.4609102VP2140N_part74": true,
	"ES.SDGC.BU.4609102VP2140N_part75": true,
	"ES.SDGC.BU.4609102VP2140N_part76": true,
	"ES.SDGC.BU.4609102VP2140N_part77": true,
	"ES.SDGC.BU.4609102VP2140N_part78": true,
	"ES.SDGC.BU.4609102VP2140N_part79": true,
	"ES.SDGC.BU.4609102VP2140N_part80": true,
	"ES.SDGC.BU.4609102VP2140N_part81": true,
	"ES.SDGC.BU.4609102VP2140N_part82": true,
	"ES.SDGC.BU.4609102VP2140N_part83": true,
	"ES.SDGC.BU.4609102VP2140N_part84": true,
	"ES.SDGC.BU.4609102VP2140N_part85": true,
	"ES.SDGC.BU.4609102VP2140N_part86": true,
	"ES.SDGC.BU.4609102VP2140N_part87": true,
	"ES.SDGC.BU.4609102VP2140N_part88": true,
	"ES.SDGC.BU.4609102VP2140N_part89": true,
	"ES.SDGC.BU.4609102VP2140N_part90": true,
	"ES.SDGC.BU.4609102VP2140N_part91": true,
	"ES.SDGC.BU.4609102VP2140N_part92": true,
	"ES.SDGC.BU.4609102VP2140N_part93": true,
	"ES.SDGC.BU.4609102VP2140N_part94": true,
	"ES.SDGC.BU.4609102VP2140N_part95": true,
	"ES.SDGC.BU.4609102VP2140N_part96": true,
	"ES.SDGC.BU.4609102VP2140N_part97": true,
	"ES.SDGC.BU.4609102VP2140N_part98": true,
	"ES.SDGC.BU.4609102VP2140N_part99": true,
	"ES.SDGC.BU.4609102VP2140N_part100": true,
	"ES.SDGC.BU.4609102VP2140N_part101": true,
	"ES.SDGC.BU.4609102VP2140N_part102": true,
	"ES.SDGC.BU.4609102VP2140N_part103": true,
	"ES.SDGC.BU.4609102VP2140N_part104": true,
	"ES.SDGC.BU.4609102VP2140N_part105": true,
	"ES.SDGC.BU.4609102VP2140N_part106": true,
	"ES.SDGC.BU.4609102VP2140N_part107": true,
	"ES.SDGC.BU.4609102VP2140N_part108": true,
	"ES.SDGC.BU.4609102VP2140N_part109": true,
	"ES.SDGC.BU.4609102VP2140N_part110": true,
	"ES.SDGC.BU.4609102VP2140N_part111": true,
	"ES.SDGC.BU.4609102VP2140N_part112": true,
	"ES.SDGC.BU.4609102VP2140N_part113": true,
	"ES.SDGC.BU.4609102VP2140N_part114": true,
	"ES.SDGC.BU.4609102VP2140N_part115": true,
	"ES.SDGC.BU.4609102VP2140N_part116": true,
	"ES.SDGC.BU.4609102VP2140N_part117": true,
	"ES.SDGC.BU.4609102VP2140N_part118": true,
	"ES.SDGC.BU.4609102VP2140N_part119": true,
	"ES.SDGC.BU.4609102VP2140N_part120": true,
	"ES.SDGC.BU.4609102VP2140N_part121": true,
	"ES.SDGC.BU.4609102VP2140N_part122": true,
	"ES.SDGC.BU.4609102VP2140N_part123": true,
	"ES.SDGC.BU.4609102VP2140N_part124": true,
	"ES.SDGC.BU.4609102VP2140N_part125": true,
	"ES.SDGC.BU.4609102VP2140N_part126": true,
	"ES.SDGC.BU.4609102VP2140N_part127": true,
	"ES.SDGC.BU.4609102VP2140N_part128": true,
	"ES.SDGC.BU.4609102VP2140N_part129": true,
	"ES.SDGC.BU.4609102VP2140N_part130": true,
	"ES.SDGC.BU.4609102VP2140N_part131": true,
	"ES.SDGC.BU.4609102VP2140N_part132": true,
	"ES.SDGC.BU.4609102VP2140N_part133": true,
	"ES.SDGC.BU.4609102VP2140N_part134": true,
	"ES.SDGC.BU.4609102VP2140N_part135": true,
	"ES.SDGC.BU.4609102VP2140N_part136": true,
	"ES.SDGC.BU.4609102VP2140N_part137": true,
	"ES.SDGC.BU.4609102VP2140N_part138": true,
	"ES.SDGC.BU.4609102VP2140N_part139": true,
	"ES.SDGC.BU.4609102VP2140N_part140": true,
	"ES.SDGC.BU.4609102VP2140N_part141": true,
	"ES.SDGC.BU.4609102VP2140N_part142": true,
	"ES.SDGC.BU.4609102VP2140N_part143": true,
	"ES.SDGC.BU.4609102VP2140N_part144": true,
	"ES.SDGC.BU.4609102VP2140N_part145": true,
	"ES.SDGC.BU.4609102VP2140N_part146": true,
	"ES.SDGC.BU.4609102VP2140N_part147": true,
	"ES.SDGC.BU.4609102VP2140N_part148": true,
	"ES.SDGC.BU.4609102VP2140N_part149": true,
	"ES.SDGC.BU.4609102VP2140N_part150": true,
	"ES.SDGC.BU.4609102VP2140N_part151": true,
	"ES.SDGC.BU.4609102VP2140N_part152": true,
	"ES.SDGC.BU.4609102VP2140N_part153": true,
	"ES.SDGC.BU.4609102VP2140N_part154": true,
	"ES.SDGC.BU.4609102VP2140N_part155": true,
	"ES.SDGC.BU.4609102VP2140N_part156": true,
	"ES.SDGC.BU.4609102VP2140N_part157": true,
	"ES.SDGC.BU.4609102VP2140N_part158": true,
	"ES.SDGC.BU.4609102VP2140N_part159": true,
	"ES.SDGC.BU.4609102VP2140N_part160": true,
	"ES.SDGC.BU.4609102VP2140N_part161": true,
	"ES.SDGC.BU.4609102VP2140N_part162": true,
	"ES.SDGC.BU.4609102VP2140N_part163": true,
	"ES.SDGC.BU.4609102VP2140N_part164": true,
	"ES.SDGC.BU.4609102VP2140N_part165": true,
	"ES.SDGC.BU.4609102VP2140N_part166": true,
	"ES.SDGC.BU.4609102VP2140N_part167": true,
	"ES.SDGC.BU.4609102VP2140N_part168": true,
	"ES.SDGC.BU.4609102VP2140N_part169": true,
	"ES.SDGC.BU.4609102VP2140N_part170": true,
	"ES.SDGC.BU.4609102VP2140N_part171": true,
	"ES.SDGC.BU.4609102VP2140N_part172": true,
	"ES.SDGC.BU.4508813VP2140N_part1": true,
	"ES.SDGC.BU.4508813VP2140N_part2": true,
	"ES.SDGC.BU.4508813VP2140N_part3": true,
	"ES.SDGC.BU.4508813VP2140N_part4": true,
	"ES.SDGC.BU.4507215VP2140N_part1": true,
	"ES.SDGC.BU.4507215VP2140N_part2": true,
	"ES.SDGC.BU.4507215VP2140N_part3": true,
	"ES.SDGC.BU.4507215VP2140N_part4": true,
	"ES.SDGC.BU.4507215VP2140N_part5": true,
	"ES.SDGC.BU.4507215VP2140N_part6": true,
	"ES.SDGC.BU.7136402VP3173E_part2": true,
	"ES.SDGC.BU.7136402VP3173E_part3": true,
	"ES.SDGC.BU.7136402VP3173E_part4": true,
	"ES.SDGC.BU.7136402VP3173E_part5": true,
	"ES.SDGC.BU.7136402VP3173E_part6": true,
	"ES.SDGC.BU.7136402VP3173E_part7": true,
	"ES.SDGC.BU.7136402VP3173E_part8": true,
	"ES.SDGC.BU.7134610VP3173C_part1": true,
	"ES.SDGC.BU.7134610VP3173C_part2": true,
	"ES.SDGC.BU.7134610VP3173C_part3": true,
	"ES.SDGC.BU.7134610VP3173C_part4": true,
	"ES.SDGC.BU.7134610VP3173C_part5": true,
	"ES.SDGC.BU.7134610VP3173C_part6": true,
	"ES.SDGC.BU.6729037VP2162N_part1": true,
	"ES.SDGC.BU.4439203VP3143G_part2": true,
	"ES.SDGC.BU.8034008VP3183C_part1": true,
	"ES.SDGC.BU.8034008VP3183C_part3": true,
	"ES.SDGC.BU.8034008VP3183C_part4": true,
	"ES.SDGC.BU.8034008VP3183C_part5": true,
	"ES.SDGC.BU.8034008VP3183C_part9": true,
	"ES.SDGC.BU.8034008VP3183C_part10": true,
	"ES.SDGC.BU.8034008VP3183C_part11": true,
	"ES.SDGC.BU.8034003VP3183C_part4": true,
	"ES.SDGC.BU.8034003VP3183C_part5": true,
	"ES.SDGC.BU.8034003VP3183C_part6": true,
	"ES.SDGC.BU.5226403VP3152E_part1": true,
	"ES.SDGC.BU.5226403VP3152E_part2": true,
	"ES.SDGC.BU.000411700VP41A_part1": true,
	"ES.SDGC.BU.6447801VP3164E_part2": true,
	"ES.SDGC.BU.6447801VP3164E_part3": true,
	"ES.SDGC.BU.6447801VP3164E_part4": true,
	"ES.SDGC.BU.6447801VP3164E_part5": true,
	"ES.SDGC.BU.6447801VP3164E_part6": true,
	"ES.SDGC.BU.6447801VP3164E_part7": true,
	"ES.SDGC.BU.6447801VP3164E_part8": true,
	"ES.SDGC.BU.6447801VP3164E_part9": true,
	"ES.SDGC.BU.6447801VP3164E_part10": true,
	"ES.SDGC.BU.6447801VP3164E_part11": true,
	"ES.SDGC.BU.6447801VP3164E_part12": true,
	"ES.SDGC.BU.6447801VP3164E_part13": true,
	"ES.SDGC.BU.6447801VP3164E_part14": true,
	"ES.SDGC.BU.6447801VP3164E_part15": true,
	"ES.SDGC.BU.6447801VP3164E_part16": true,
	"ES.SDGC.BU.6447801VP3164E_part17": true,
	"ES.SDGC.BU.6447801VP3164E_part18": true,
	"ES.SDGC.BU.6447801VP3164E_part19": true,
	"ES.SDGC.BU.6447801VP3164E_part20": true,
	"ES.SDGC.BU.6447801VP3164E_part21": true,
	"ES.SDGC.BU.6447801VP3164E_part22": true,
	"ES.SDGC.BU.6447801VP3164E_part23": true,
	"ES.SDGC.BU.6447801VP3164E_part24": true,
	"ES.SDGC.BU.6447801VP3164E_part25": true,
	"ES.SDGC.BU.6447801VP3164E_part26": true,
	"ES.SDGC.BU.6447801VP3164E_part27": true,
	"ES.SDGC.BU.6447801VP3164E_part28": true,
	"ES.SDGC.BU.6447801VP3164E_part29": true,
	"ES.SDGC.BU.6447801VP3164E_part30": true,
	"ES.SDGC.BU.6447801VP3164E_part31": true,
	"ES.SDGC.BU.6447801VP3164E_part32": true,
	"ES.SDGC.BU.6447801VP3164E_part33": true,
	"ES.SDGC.BU.6447801VP3164E_part34": true,
	"ES.SDGC.BU.6241010VP3164A_part1": true,
	"ES.SDGC.BU.6241010VP3164A_part2": true,
	"ES.SDGC.BU.6241010VP3164A_part3": true,
	"ES.SDGC.BU.6241010VP3164A_part4": true,
	"ES.SDGC.BU.6637801VP3163F_part1": true,
	"ES.SDGC.BU.6835101VP3163F_part2": true,
	"ES.SDGC.BU.6835101VP3163F_part3": true,
	"ES.SDGC.BU.6835101VP3163F_part4": true,
	"ES.SDGC.BU.6835101VP3163F_part5": true,
	"ES.SDGC.BU.6835101VP3163F_part6": true,
	"ES.SDGC.BU.6835101VP3163F_part7": true,
	"ES.SDGC.BU.6835101VP3163F_part8": true,
	"ES.SDGC.BU.6835101VP3163F_part9": true,
	"ES.SDGC.BU.6835101VP3163F_part10": true,
	"ES.SDGC.BU.6835101VP3163F_part11": true,
	"ES.SDGC.BU.6835101VP3163F_part12": true,
	"ES.SDGC.BU.6730054VP3163B_part3": true,
	"ES.SDGC.BU.6730054VP3163B_part4": true,
	"ES.SDGC.BU.6730054VP3163B_part5": true,
	"ES.SDGC.BU.6730054VP3163B_part6": true,
	"ES.SDGC.BU.6730054VP3163B_part7": true,
	"ES.SDGC.BU.6730054VP3163B_part8": true,
	"ES.SDGC.BU.6730054VP3163B_part9": true,
	"ES.SDGC.BU.6730054VP3163B_part10": true,
	"ES.SDGC.BU.6730054VP3163B_part11": true,
	"ES.SDGC.BU.6730039VP3163B_part1": true,
	"ES.SDGC.BU.6730039VP3163B_part12": true,
	"ES.SDGC.BU.6730039VP3163B_part13": true,
	"ES.SDGC.BU.6730039VP3163B_part14": true,
	"ES.SDGC.BU.6730039VP3163B_part15": true,
	"ES.SDGC.BU.6730039VP3163B_part19": true,
	"ES.SDGC.BU.6730039VP3163B_part20": true,
	"ES.SDGC.BU.6730039VP3163B_part22": true,
	"ES.SDGC.BU.6730039VP3163B_part23": true,
	"ES.SDGC.BU.6730039VP3163B_part24": true,
	"ES.SDGC.BU.6730039VP3163B_part25": true,
	"ES.SDGC.BU.6730039VP3163B_part26": true,
	"ES.SDGC.BU.6730039VP3163B_part27": true,
	"ES.SDGC.BU.6730039VP3163B_part28": true,
	"ES.SDGC.BU.6730039VP3163B_part29": true,
	"ES.SDGC.BU.6730039VP3163B_part30": true,
	"ES.SDGC.BU.6730039VP3163B_part31": true,
	"ES.SDGC.BU.6730039VP3163B_part32": true,
	"ES.SDGC.BU.6730039VP3163B_part33": true,
	"ES.SDGC.BU.6730039VP3163B_part34": true,
	"ES.SDGC.BU.6730039VP3163B_part35": true,
	"ES.SDGC.BU.6730039VP3163B_part36": true,
	"ES.SDGC.BU.6730039VP3163B_part37": true,
	"ES.SDGC.BU.6730039VP3163B_part38": true,
	"ES.SDGC.BU.6730039VP3163B_part39": true,
	"ES.SDGC.BU.6730039VP3163B_part40": true,
	"ES.SDGC.BU.6730039VP3163B_part41": true,
	"ES.SDGC.BU.6730039VP3163B_part42": true,
	"ES.SDGC.BU.6730039VP3163B_part43": true,
	"ES.SDGC.BU.6730039VP3163B_part44": true,
	"ES.SDGC.BU.6730039VP3163B_part45": true,
	"ES.SDGC.BU.6730039VP3163B_part46": true,
	"ES.SDGC.BU.6730039VP3163B_part47": true,
	"ES.SDGC.BU.6730039VP3163B_part48": true,
	"ES.SDGC.BU.6730039VP3163B_part49": true,
	"ES.SDGC.BU.5751019VP3155B_part2": true,
	"ES.SDGC.BU.4929201VP3142H_part1": true,
	"ES.SDGC.BU.4929201VP3142H_part2": true,
	"ES.SDGC.BU.4929201VP3142H_part3": true,
	"ES.SDGC.BU.4929201VP3142H_part4": true,
	"ES.SDGC.BU.4929201VP3142H_part5": true,
	"ES.SDGC.BU.4929401VP3142H_part1": true,
	"ES.SDGC.BU.4929401VP3142H_part2": true,
	"ES.SDGC.BU.4929401VP3142H_part3": true,
	"ES.SDGC.BU.4929401VP3142H_part4": true,
	"ES.SDGC.BU.4929401VP3142H_part5": true,
	"ES.SDGC.BU.4324017VP3142C_part1": true,
	"ES.SDGC.BU.4324017VP3142C_part2": true,
	"ES.SDGC.BU.4324017VP3142C_part3": true,
	"ES.SDGC.BU.4324017VP3142C_part4": true,
	"ES.SDGC.BU.4324017VP3142C_part5": true,
	"ES.SDGC.BU.4324017VP3142C_part6": true,
	"ES.SDGC.BU.4324023VP3142C_part1": true,
	"ES.SDGC.BU.4324023VP3142C_part2": true,
	"ES.SDGC.BU.4324023VP3142C_part3": true,
	"ES.SDGC.BU.4324023VP3142C_part4": true,
	"ES.SDGC.BU.4324023VP3142C_part5": true,
	"ES.SDGC.BU.4324023VP3142C_part6": true,
	"ES.SDGC.BU.4427024VP3142E_part6": true,
	"ES.SDGC.BU.4427024VP3142E_part7": true,
	"ES.SDGC.BU.4427024VP3142E_part8": true,
	"ES.SDGC.BU.4427024VP3142E_part2": true,
	"ES.SDGC.BU.4427024VP3142E_part3": true,
	"ES.SDGC.BU.4427024VP3142E_part4": true,
	"ES.SDGC.BU.4127024VP3142E_part4": true,
	"ES.SDGC.BU.3321001VP3132A_part1": true,
	"ES.SDGC.BU.3321001VP3132A_part2": true,
	"ES.SDGC.BU.3422601VP3132A_part1": true,
	"ES.SDGC.BU.3422601VP3132A_part2": true,
	"ES.SDGC.BU.3422601VP3132A_part3": true,
	"ES.SDGC.BU.2924104VP3122D_part1": true,
	"ES.SDGC.BU.2924104VP3122D_part2": true,
	"ES.SDGC.BU.3227401VP3132G_part1": true,
	"ES.SDGC.BU.3227401VP3132G_part2": true,
}


const CUSTOM_LANDMARK_PARCELS := {
	# Edificios completos con la extrusión nativa recortada. El JSON
	# de zona carga el modelo, pero no desactiva por sí solo estos paños.
	"4218301VP3141G": true, # Biblioteca Central
	"4419013VP3141G": true, # Tabacalera
	"4923101VP3142D": true, # Estación Marítima
	"4624501VP3142D": true, # Estación de autobuses
	"0706202VP3100F": true, # Galería Culturas
	"6838701VP3163H": true, # Gran Hotel Sardinero
	"9214551VP2191C": true, # Universidad Europea del Atlántico
	"7037401VP3173E": true, # Balneario de La Concha / BNS
	"6431020VP3163A": true, # Mercado de Miranda
	"6124701VP3162C": true, # Caseta de Bombas
	# Edificio Castilla y manzana contigua, sin Repsol.
	"3416101VP3131E": true,
	"3517003VP3131F": true,
	"3517006VP3131F": true,
	"3517008VP3131F": true,
	"3517009VP3131F": true,
	"3517010VP3131F": true,
	"3517004VP3131F": true,
	"3517005VP3131F": true,
	"3517007VP3131F": true,
	"3517011VP3131F": true,
	"3517012VP3131F": true,
	"3517013VP3131F": true,
}


static func is_custom_landmark_part(part: Dictionary) -> bool:
	var id := str(part.get("part_id", ""))
	return CUSTOM_LANDMARK_PART_IDS.has(id) or CUSTOM_LANDMARK_PARCELS.has(id.trim_prefix("ES.SDGC.BU.").get_slice("_", 0))


static func extract_chunk_facades(
	b_data: Dictionary,
	chunk_center_xz: Vector2,
	narrow_wall_bkeys: Dictionary = {},
	min_width_override: float = -1.0,
	building_filter: Dictionary = {}
) -> Dictionary:
	# Los paños estrechos solo se buscan si hay reglas de textura explícitas o si lo pide AutoFacadeSystem.
	var narrow_only := (min_width_override < 0.0) and not narrow_wall_bkeys.is_empty()
	var faces_by_id: Dictionary = {}
	var faces_list: Array[Dictionary] = []
	var building_footprints: Array[PackedVector2Array] = []
	var part_volumes: Array[Dictionary] = []

	var buildings_raw: Variant = b_data.get("buildings", [])
	if not (buildings_raw is Array):
		return {"faces_by_id": faces_by_id, "faces_list": faces_list, "building_footprints": building_footprints, "part_volumes": part_volumes}

	for bv in (buildings_raw as Array):
		if not (bv is Dictionary):
			continue
		var b: Dictionary = bv as Dictionary
		var raw_key: String = str(b.get("ref_catastro", ""))
		if raw_key.is_empty():
			raw_key = str(b.get("id", ""))
		var b_key: String = clean_key(raw_key)
		if b_key.is_empty() or (narrow_only and not narrow_wall_bkeys.has(b_key)) or (not building_filter.is_empty() and not building_filter.has(b_key)):
			continue

		var ground_pois_v: Variant = b.get("ground_floor_pois", [])
		var ground_pois: Array = (ground_pois_v as Array) if (ground_pois_v is Array) else []
		var is_commercial: bool = bool(b.get("is_commercial", false))
		var raw_candidates: Array[Dictionary] = []
		var parts_v: Variant = b.get("parts", [])
		var parts: Array = (parts_v as Array) if (parts_v is Array) else []

		for part_idx in range(parts.size()):
			var pv: Variant = parts[part_idx]
			if not (pv is Dictionary):
				continue
			var part: Dictionary = pv as Dictionary
			if bool(part.get("is_ground_or_courtyard", false)):
				continue
			var height_m: float = float(part.get("height_m", 0.0))
			if height_m < MIN_FACE_HEIGHT_M:
				continue

			var raw_ring_v: Variant = part.get("outer_ring_local", [])
			if not (raw_ring_v is Array):
				continue
			var ring: Array[Vector2] = []
			for ptv in (raw_ring_v as Array):
				if ptv is Array and (ptv as Array).size() >= 2:
					var pa: Array = ptv as Array
					ring.append(Vector2(float(pa[0]), float(pa[1])))
			if ring.size() >= 2 and ring[0].is_equal_approx(ring[ring.size() - 1]):
				ring.pop_back()
			var n: int = ring.size()
			if n < 3:
				continue

			var poly_world := PackedVector2Array()
			poly_world.resize(n)
			var area2: float = 0.0
			var pmin_x: float = 1e12
			var pmin_z: float = 1e12
			var pmax_x: float = -1e12
			var pmax_z: float = -1e12
			for i in range(n):
				var p0: Vector2 = ring[i]
				var p1: Vector2 = ring[(i + 1) % n]
				area2 += p0.x * p1.y - p1.x * p0.y
				var pw := p0 + chunk_center_xz
				poly_world[i] = pw
				pmin_x = minf(pmin_x, pw.x)
				pmin_z = minf(pmin_z, pw.y)
				pmax_x = maxf(pmax_x, pw.x)
				pmax_z = maxf(pmax_z, pw.y)
			if absf(area2) < 1e-4:
				continue
			building_footprints.append(poly_world)

			var is_cw: bool = area2 > 0.0
			var floors: int = maxi(1, int(part.get("floors_cleaned", 1)))
			var base_y: float = float(part.get("base_elevation_m", 0.0))
			var t_min_y: float = float(part.get("terrain_z_min_m", base_y))
			var t_max_y: float = float(part.get("terrain_z_max_m", base_y))
			var found_y: float = float(part.get("foundation_bottom_y_m", base_y - 5.0))
			var usage_cat: String = str(b.get("usage_catastro", ""))
			var yr_built: int = str(b.get("year_built", "0")).to_int()
			part_volumes.append({
				"building_key": b_key,
				"part_index": part_idx,
				"min_x": pmin_x,
				"min_z": pmin_z,
				"max_x": pmax_x,
				"max_z": pmax_z,
				"base_y": base_y,
				"top_y": base_y + height_m,
				"poly": poly_world,
			})

			if is_custom_landmark_part(part):
				continue

			for i in range(n):
				var a: Vector2 = ring[i]
				var b_pt: Vector2 = ring[(i + 1) % n]
				var d: Vector2 = b_pt - a
				var width: float = d.length()
				if min_width_override >= 0.0:
					if width < min_width_override:
						continue
				elif narrow_only:
					if width < MIN_NARROW_WALL_WIDTH_M or width >= MIN_FACE_WIDTH_M:
						continue
				elif width < MIN_FACE_WIDTH_M:
					continue

				var nx: float = (d.y / width) if is_cw else (-d.y / width)
				var nz: float = (-d.x / width) if is_cw else (d.x / width)
				var mid_loc: Vector2 = 0.5 * (a + b_pt)
				var mw_x: float = mid_loc.x + chunk_center_xz.x
				var mw_z: float = mid_loc.y + chunk_center_xz.y
				var card: String = cardinal_from_normal(nx, nz)
				var az_i: int = azimuth_deg(nx, nz)
				var sig: String = "%s|%d|%d|%d|%d|%d|%d" % [
					b_key, q10(mw_x), q10(mw_z), q10(base_y), q10(height_m), q10(width), az_i
				]
				var face_id: String = "edif_%s_%s_%08x" % [b_key, card, fnv1a_32(sig)]

				raw_candidates.append({
					"face_id": face_id,
					"building_key": b_key,
					"building_id": str(b.get("id", b_key)),
					"part_index": part_idx,
					"a_local": a,
					"b_local": b_pt,
					"a_world": a + chunk_center_xz,
					"b_world": b_pt + chunk_center_xz,
					"mid_world": Vector3(mw_x, base_y, mw_z),
					"normal_xz": Vector2(nx, nz),
					"az_i": az_i,
					"cardinal": card,
					"width_m": width,
					"height_m": height_m,
					"floors": floors,
					"base_y": base_y,
					"terrain_min_y": t_min_y,
					"terrain_max_y": t_max_y,
					"foundation_bottom_y": found_y,
					"is_commercial": is_commercial,
					"usage": usage_cat,
					"year_built": yr_built,
					"pois": [],
				})

		# Orden y deduplicacion canonicos (identico a export_agent_guide.py).
		raw_candidates.sort_custom(func(fa: Dictionary, fb: Dictionary) -> bool:
			var a_fl: int = int(fa["floors"])
			var b_fl: int = int(fb["floors"])
			if a_fl != b_fl:
				return a_fl > b_fl
			var a_h: int = q10(float(fa["height_m"]))
			var b_h: int = q10(float(fb["height_m"]))
			if a_h != b_h:
				return a_h > b_h
			var a_az: int = int(fa["az_i"])
			var b_az: int = int(fb["az_i"])
			if a_az != b_az:
				return a_az < b_az
			var a_mw: Vector3 = fa["mid_world"] as Vector3
			var b_mw: Vector3 = fb["mid_world"] as Vector3
			var axq: int = q10(a_mw.x)
			var bxq: int = q10(b_mw.x)
			if axq != bxq:
				return axq < bxq
			var azq: int = q10(a_mw.z)
			var bzq: int = q10(b_mw.z)
			if azq != bzq:
				return azq < bzq
			return str(fa["face_id"]) < str(fb["face_id"])
		)

		var b_unique_faces: Array[Dictionary] = []
		var seen_fids: Dictionary = {}
		for fc in raw_candidates:
			var fid: String = str(fc["face_id"])
			if seen_fids.has(fid):
				continue
			seen_fids[fid] = true
			b_unique_faces.append(fc)

		for poiv in ([] if narrow_only else ground_pois):
			if not (poiv is Dictionary):
				continue
			var poi: Dictionary = poiv as Dictionary
			var p_loc: Variant = poi.get("door_pos_local")
			if p_loc == null or not (p_loc is Array) or (p_loc as Array).size() < 3:
				p_loc = poi.get("pos_local")
			if p_loc == null or not (p_loc is Array) or (p_loc as Array).size() < 3 or b_unique_faces.is_empty():
				continue
			var p_arr: Array = p_loc as Array
			var px: float = float(p_arr[0])
			var pz: float = float(p_arr[2])
			var best_idx: int = -1
			var best_d2: float = 1e12
			for fi in range(b_unique_faces.size()):
				var fd: Dictionary = b_unique_faces[fi]
				var fa: Vector2 = fd["a_local"] as Vector2
				var fb: Vector2 = fd["b_local"] as Vector2
				var d2: float = _dist_pt_to_seg_sq_2d(px, pz, fa.x, fa.y, fb.x, fb.y)
				if d2 < best_d2:
					best_d2 = d2
					best_idx = fi
			if best_idx >= 0 and best_d2 <= 64.0:
				(b_unique_faces[best_idx]["pois"] as Array).append({
					"name": str(poi.get("name", "")),
					"category": str(poi.get("category", "comercio")),
				})

		for f in b_unique_faces:
			faces_by_id[str(f["face_id"])] = f
			faces_list.append(f)

	return {
		"faces_by_id": faces_by_id,
		"faces_list": faces_list,
		"building_footprints": building_footprints,
		"part_volumes": part_volumes,
	}


static func build_facade_dressing(
	face: Dictionary,
	rule: Dictionary,
	catalog: AssetCatalog,
	height_sampler: Callable,
	out_overlay_meshes: Array,
	out_instances: Dictionary,
	out_wall_quads: Variant = null
) -> void:
	var a_w: Vector2 = face["a_world"] as Vector2
	var b_w: Vector2 = face["b_world"] as Vector2
	var nrm2: Vector2 = face["normal_xz"] as Vector2
	var width_m: float = float(face["width_m"])
	var height_m: float = float(face["height_m"])
	var floors: int = maxi(1, int(face["floors"]))
	var base_y: float = float(face["base_y"])
	var top_y: float = base_y + height_m

	var axis_z: Vector3 = Vector3(nrm2.x, 0.0, nrm2.y).normalized()
	var axis_y: Vector3 = Vector3.UP
	var axis_x: Vector3 = axis_y.cross(axis_z).normalized()
	var wall_basis := Basis(axis_x, axis_y, axis_z)

	var y_a: float = float(height_sampler.call(a_w.x, a_w.y))
	var y_b: float = float(height_sampler.call(b_w.x, b_w.y))
	var y_ground_min: float = minf(y_a, y_b)
	var y_ground_max: float = maxf(y_a, y_b)
	for t in PackedFloat32Array([0.25, 0.5, 0.75]):
		var pt: Vector2 = a_w.lerp(b_w, t)
		var y_s: float = float(height_sampler.call(pt.x, pt.y))
		y_ground_min = minf(y_ground_min, y_s)
		y_ground_max = maxf(y_ground_max, y_s)

	var mid_w: Vector2 = 0.5 * (a_w + b_w)
	var da: Vector3 = Vector3(a_w.x - mid_w.x, 0.0, a_w.y - mid_w.y)
	var db: Vector3 = Vector3(b_w.x - mid_w.x, 0.0, b_w.y - mid_w.y)
	var xa: float = da.dot(axis_x)
	var xb: float = db.dot(axis_x)
	var u_left: float = minf(xa, xb)
	var u_right: float = maxf(xa, xb)
	var y_left: float = y_a if xa <= xb else y_b
	var y_right: float = y_b if xa <= xb else y_a

	var wall_mat_id: String = str(rule.get("pisos_material", rule.get("material", "")))
	var zocalo_mat_id: String = str(rule.get("zocalo_material", ""))
	var skip_wall_quads: bool = bool(rule.get("skip_wall_quads", false))
	var wall_plane_push: float = 0.014 if skip_wall_quads else 0.012

	var zocalo_top_y: float = clampf(maxf(y_ground_max + 0.35, base_y + 0.35), base_y + 0.25, top_y - 0.5)
	var mid_overlay_origin: Vector3 = Vector3(mid_w.x, 0.0, mid_w.y) + axis_z * 0.020
	var use_batch_vc: bool = out_wall_quads is Dictionary
	var corner_pad: float = 0.025

	if not skip_wall_quads:
		if not zocalo_mat_id.is_empty() and catalog.has_material_or_texture(zocalo_mat_id):
			var z_tint := Color(0.84, 0.83, 0.80)
			var z_mat := catalog.get_surface_material(
				zocalo_mat_id,
				Color.WHITE if use_batch_vc else z_tint,
				Vector2.ZERO, Vector2.ONE, 0.92, 0.95,
				null, null, false, use_batch_vc
			)
			_emit_or_batch_quad(
				mid_overlay_origin, axis_x, axis_z,
				u_left - corner_pad, y_left - 0.85,
				u_right + corner_pad, y_right - 0.85,
				zocalo_top_y, zocalo_top_y,
				z_mat, "z_%s" % zocalo_mat_id,
				out_wall_quads, out_overlay_meshes, z_tint
			)
			wall_plane_push = 0.026

		if not wall_mat_id.is_empty() and catalog.has_material_or_texture(wall_mat_id) and top_y > zocalo_top_y + 0.15:
			var wall_tint: Color = Color(str(rule.get("color", "#FFFFFF"))) if rule.has("color") else Color.WHITE
			var w_start_y: float = zocalo_top_y if not zocalo_mat_id.is_empty() else y_ground_min - 0.4
			var w_mat := catalog.get_surface_material(
				wall_mat_id,
				Color.WHITE if use_batch_vc else wall_tint,
				Vector2.ZERO, Vector2.ONE, 0.85, 0.90,
				null, null, false, use_batch_vc
			)
			_emit_or_batch_quad(
				mid_overlay_origin, axis_x, axis_z,
				u_left - corner_pad, w_start_y,
				u_right + corner_pad, w_start_y,
				top_y, top_y,
				w_mat, "w_%s" % wall_mat_id,
				out_wall_quads, out_overlay_meshes, wall_tint
			)
			wall_plane_push = 0.026

	var z_plane: float = float(rule.get("offset_muro_m", wall_plane_push))
	var min_opening_y: float = float(rule.get("min_opening_y", -1e6))
	var is_auto: bool = bool(rule.get("auto_mode", false))
	var is_exposed_medianera: bool = bool(rule.get("is_exposed_medianera", false))
	var occ_fn: Callable = rule.get("_occlusion_fn", Callable()) as Callable

	var ground_h: float = float(rule.get("altura_pb_m", clampf(3.9 if floors >= 2 else height_m - 0.35, 3.0, 4.5)))
	var parapet_h: float = 0.50 if floors >= 2 else 0.35
	var upper_h: float = clampf((height_m - parapet_h - ground_h) / float(maxi(1, floors - 1)), 2.65, 3.55) if floors >= 2 else clampf(height_m - parapet_h, 2.65, 4.2)

	# 1. Planta baja (portal, tienda, bar, escaparate, porton)
	var pb_v: Variant = rule.get("planta_baja", {})
	var pb_cfg: Dictionary = (pb_v as Dictionary) if (pb_v is Dictionary) else {}
	var pb_tipo: String = str(pb_cfg.get("tipo", ""))
	var has_pb_bays: bool = rule.has("planta_baja_modulos") and (rule["planta_baja_modulos"] is Array) and not (rule["planta_baja_modulos"] as Array).is_empty()
	if has_pb_bays:
		for bv in (rule["planta_baja_modulos"] as Array):
			if not (bv is Dictionary):
				continue
			var b_dict: Dictionary = bv as Dictionary
			var b_tipo: String = str(b_dict.get("tipo", ""))
			var b_u: float = float(b_dict.get("u_m", 0.0))
			var mod_id: String = ""
			var half_w: float = 1.05
			match b_tipo:
				"portal":
					mod_id = "bajo_mod_portal_marco"
					half_w = 0.87
				"tienda":
					mod_id = "bajo_mod_escaparate_tienda"
					half_w = 1.10
				"bar":
					mod_id = "bajo_mod_bar"
					half_w = 1.10
				"persiana":
					mod_id = "bajo_mod_persiana"
					half_w = 1.08
				"bajo_ciego":
					mod_id = "bajo_mod_ciego"
					half_w = 1.03
			if mod_id.is_empty() or absf(b_u) + half_w > 0.5 * width_m - 0.08:
				continue
			var bay_world: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * b_u
			var bay_y: float = clampf(float(height_sampler.call(bay_world.x, bay_world.y)) + 0.02, y_ground_min, y_ground_max + 0.14)
			if bay_y < min_opening_y - 0.15 or bay_y + 2.45 > top_y - 0.15:
				continue
			if occ_fn.is_valid() and bool(occ_fn.call(bay_world, axis_x, axis_z, half_w * 0.85, bay_y + 0.15, bay_y + 2.40)):
				continue
			var bay_origin := Vector3(bay_world.x, bay_y, bay_world.y) + axis_z * z_plane
			if catalog.has_model_fast(mod_id):
				_add_instance(out_instances, mod_id, Transform3D(wall_basis, bay_origin))
			var b_aplique: String = str(b_dict.get("aplique", ""))
			if b_tipo == "portal":
				if catalog.has_model_fast("puerta_doble_sin_muro"):
					_add_instance(out_instances, "puerta_doble_sin_muro", Transform3D(wall_basis, bay_origin + axis_z * 0.015))
				if catalog.has_model_fast("numero_portal_neutro"):
					_add_instance(out_instances, "numero_portal_neutro", Transform3D(wall_basis, bay_origin + Vector3(0.0, 2.38, 0.0) + axis_z * 0.025))
				var lap: String = b_aplique if not b_aplique.is_empty() else "aplique_farol"
				if catalog.has_model_fast(lap) and absf(b_u + 0.92) + 0.25 <= 0.5 * width_m - 0.08 and bay_y + 2.40 <= top_y - 0.25:
					_add_instance(out_instances, lap, Transform3D(wall_basis, bay_origin + axis_x * 0.92 + Vector3(0.0, 2.35, 0.0)))
			elif b_tipo == "tienda" or b_tipo == "bar":
				var toldo_id: String = str(b_dict.get("toldo_id", ""))
				if not toldo_id.is_empty() and catalog.has_model_fast(toldo_id) and bay_y + 2.75 <= top_y:
					_add_instance(out_instances, toldo_id, Transform3D(wall_basis, bay_origin + Vector3(0.0, 2.46, 0.0) + axis_z * 0.02))
				if not b_aplique.is_empty() and catalog.has_model_fast(b_aplique) and bay_y + 2.42 <= top_y - 0.25 and absf(b_u + 1.02) + 0.22 <= 0.5 * width_m - 0.08:
					_add_instance(out_instances, b_aplique, Transform3D(wall_basis, bay_origin + axis_x * 1.02 + Vector3(0.0, 2.36, 0.0) + axis_z * 0.02))
	if not pb_tipo.is_empty() and width_m >= 2.15 and not has_pb_bays:
		var pb_y: float = clampf(float(height_sampler.call(mid_w.x, mid_w.y)) + 0.02, y_ground_min, y_ground_max + 0.12)
		var pb_ok: bool = pb_y >= min_opening_y - 0.15 and pb_y + 2.3 <= top_y
		if pb_ok and occ_fn.is_valid():
			pb_ok = not bool(occ_fn.call(mid_w, axis_x, axis_z, 0.9, pb_y + 0.15, pb_y + 2.25))
		if pb_ok:
			var door_id: String = str(pb_cfg.get("puerta_id", ""))
			if door_id.is_empty():
				match pb_tipo:
					"portal":
						door_id = "puerta_doble_sin_muro"
					"porton", "garaje":
						door_id = "porton_estriado_sin_muro"
					_:
						door_id = "puerta_madera_sin_muro"
			var door_u: float = float(pb_cfg.get("puerta_offset_m", 0.0))
			if catalog.has_model_fast(door_id):
				var door_pos: Vector3 = Vector3(mid_w.x, pb_y, mid_w.y) + axis_x * door_u + axis_z * z_plane
				_add_instance(out_instances, door_id, Transform3D(wall_basis, door_pos))
			if pb_tipo == "portal" and catalog.has_model_fast("numero_portal_neutro"):
				var num_pos: Vector3 = Vector3(mid_w.x, pb_y + 2.35, mid_w.y) + axis_x * door_u + axis_z * (z_plane + 0.01)
				_add_instance(out_instances, "numero_portal_neutro", Transform3D(wall_basis, num_pos))
			var light_id: String = str(rule.get("aplique", pb_cfg.get("aplique", "aplique_farol" if pb_tipo in ["portal", "bar"] else "aplique_moderno")))
			if not light_id.is_empty() and catalog.has_model_fast(light_id):
				var lx: float = clampf(door_u + 1.05, -0.5 * width_m + 0.5, 0.5 * width_m - 0.5)
				var l_pos: Vector3 = Vector3(mid_w.x, pb_y + 2.35, mid_w.y) + axis_x * lx + axis_z * z_plane
				_add_instance(out_instances, light_id, Transform3D(wall_basis, l_pos))
			var toldo_id: String = str(pb_cfg.get("toldo_id", rule.get("toldo_id", "")))
			if not toldo_id.is_empty() and catalog.has_model_fast(toldo_id):
				var t_pos: Vector3 = Vector3(mid_w.x, pb_y + 2.55, mid_w.y) + axis_x * door_u + axis_z * z_plane
				_add_instance(out_instances, toldo_id, Transform3D(wall_basis, t_pos))
			var rotulo_id: String = str(pb_cfg.get("rotulo_id", rule.get("rotulo_id", "")))
			if not rotulo_id.is_empty() and catalog.has_model_fast(rotulo_id):
				var r_pos: Vector3 = Vector3(mid_w.x, pb_y + 2.85, mid_w.y) + axis_x * door_u + axis_z * z_plane
				_add_instance(out_instances, rotulo_id, Transform3D(wall_basis, r_pos))

			if pb_tipo in ["tienda", "bar", "escaparate"] and width_m >= 5.2:
				var bay_u: float = -0.5 * width_m + 1.5
				while bay_u <= 0.5 * width_m - 1.5:
					if absf(bay_u - door_u) >= 1.65:
						var bay_world: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * bay_u
						var bay_ground: float = float(height_sampler.call(bay_world.x, bay_world.y))
						var sill_y: float = bay_ground + 0.45
						if sill_y + 1.5 <= top_y and (not occ_fn.is_valid() or not bool(occ_fn.call(bay_world, axis_x, axis_z, 0.9, sill_y, sill_y + 1.45))):
							_place_window_unit(
								catalog, out_instances,
								Vector3(bay_world.x, sill_y, bay_world.y) + axis_z * z_plane,
								wall_basis, "l", false, true, false, Vector2.ONE,
								false, pb_tipo == "bar" and bool(rule.get("macetero", false)), "barandilla_balcon_sola"
							)
					bay_u += 2.6

	# Extras de fachada: bajante lateral, placa de calle, rejilla en zocalo, imposta
	if bool(rule.get("canalon", false)) and width_m >= 4.2 and height_m >= 5.5 and catalog.has_model_fast("canalon_bajante"):
		var drain_u: float = clampf(u_right - 0.28, -0.5 * width_m + 0.25, 0.5 * width_m - 0.25)
		var drain_w2: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * drain_u
		var drain_seg_h: float = maxf(catalog.get_piece_size_fast("canalon_bajante").y, 1.0)
		var d_y: float = float(height_sampler.call(drain_w2.x, drain_w2.y)) - 0.05
		if d_y >= min_opening_y - 2.0 and (not occ_fn.is_valid() or not bool(occ_fn.call(drain_w2, axis_x, axis_z, 0.25, d_y + 0.5, top_y - 0.4))):
			while d_y + drain_seg_h <= top_y + 0.25:
				var d_pos: Vector3 = Vector3(drain_w2.x, d_y, drain_w2.y) + axis_z * (z_plane + 0.01)
				_add_instance(out_instances, "canalon_bajante", Transform3D(wall_basis, d_pos))
				d_y += drain_seg_h

	if bool(rule.get("imposta", false)) and floors >= 3 and width_m >= 4.0 and not is_exposed_medianera and catalog.has_model_fast("cornisa_imposta_2m"):
		var imp_y: float = base_y + ground_h - 0.18
		if imp_y >= min_opening_y and imp_y >= y_ground_max + 2.2 and imp_y + 0.25 < top_y:
			var seg_w: float = 2.0
			var span_w: float = width_m - 0.24
			var n_imp: int = maxi(1, int(floor(span_w / seg_w)))
			var rem_w: float = span_w - float(n_imp) * seg_w
			var imp_start_u: float = -0.5 * span_w
			for ii in range(n_imp):
				var iu: float = imp_start_u + (float(ii) + 0.5) * seg_w
				var iw2: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * iu
				if occ_fn.is_valid() and bool(occ_fn.call(iw2, axis_x, axis_z, 0.9, imp_y, imp_y + 0.2)):
					continue
				_add_instance(out_instances, "cornisa_imposta_2m", Transform3D(wall_basis, Vector3(iw2.x, imp_y, iw2.y) + axis_z * z_plane))
			if rem_w >= 0.45:
				var ru: float = imp_start_u + float(n_imp) * seg_w + 0.5 * rem_w
				var rw2: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * ru
				if not occ_fn.is_valid() or not bool(occ_fn.call(rw2, axis_x, axis_z, 0.4 * rem_w, imp_y, imp_y + 0.2)):
					var rbasis := wall_basis.scaled(Vector3(rem_w / seg_w, 1.0, 1.0))
					_add_instance(out_instances, "cornisa_imposta_2m", Transform3D(rbasis, Vector3(rw2.x, imp_y, rw2.y) + axis_z * z_plane))

	if bool(rule.get("placa_calle", false)) and width_m >= 5.0 and height_m >= 4.0 and not is_exposed_medianera and catalog.has_model_fast("placa_calle_sin_texto"):
		var pl_u: float = clampf(u_left + 0.65, -0.5 * width_m + 0.45, 0.5 * width_m - 0.45)
		var pl_w2: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * pl_u
		var pl_g: float = float(height_sampler.call(pl_w2.x, pl_w2.y))
		var pl_y: float = clampf(pl_g + 2.95, pl_g + 2.35, top_y - 0.75)
		if pl_y >= min_opening_y and pl_y < top_y - 0.5 and (not occ_fn.is_valid() or not bool(occ_fn.call(pl_w2, axis_x, axis_z, 0.35, pl_y, pl_y + 0.4))):
			var pl_pos: Vector3 = Vector3(pl_w2.x, pl_y, pl_w2.y) + axis_z * (z_plane + 0.005)
			_add_instance(out_instances, "placa_calle_sin_texto", Transform3D(wall_basis, pl_pos))

	if bool(rule.get("rejilla_muro", false)) and pb_tipo.is_empty() and not has_pb_bays and width_m >= 4.5 and catalog.has_model_fast("rejilla_muro_sin_muro"):
		var rg_g: float = float(height_sampler.call(mid_w.x, mid_w.y))
		var rg_y: float = clampf(rg_g + 0.45, rg_g + 0.2, top_y - 1.0)
		if rg_y >= min_opening_y and rg_y < top_y - 0.8 and (not occ_fn.is_valid() or not bool(occ_fn.call(mid_w, axis_x, axis_z, 0.35, rg_y, rg_y + 0.55))):
			var rg_pos: Vector3 = Vector3(mid_w.x, rg_y, mid_w.y) + axis_z * z_plane
			_add_instance(out_instances, "rejilla_muro_sin_muro", Transform3D(wall_basis, rg_pos))

	# 2. Vanos individuales declarados explicitamente con origen en el centro inferior del vano.
	var explicit_vanos_v: Variant = rule.get("vanos", [])
	if explicit_vanos_v is Array:
		for vv in (explicit_vanos_v as Array):
			if not (vv is Dictionary):
				continue
			var vdict: Dictionary = vv as Dictionary
			var u_val: float = float(vdict.get("u_m", 0.0))
			var v_suf: String = _resolve_window_suffix(str(vdict.get("tipo", vdict.get("sufijo", "m"))), catalog)
			var v_scale := _parse_vec2_scale(vdict.get("escala", vdict.get("escala_vano", [1.0, 1.0])))
			var sill_world_y: float
			if vdict.has("y_mundo"):
				sill_world_y = float(vdict["y_mundo"])
			elif vdict.has("altura_sobre_suelo_m"):
				var pt_u: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * u_val
				sill_world_y = float(height_sampler.call(pt_u.x, pt_u.y)) + float(vdict["altura_sobre_suelo_m"])
			else:
				sill_world_y = base_y + float(vdict.get("altura_sobre_base_m", vdict.get("altura_vano_m", 1.2)))
			if sill_world_y < min_opening_y:
				continue
			var v_pos: Vector3 = Vector3(mid_w.x, sill_world_y, mid_w.y) + axis_x * u_val + axis_z * z_plane
			_place_window_unit(
				catalog, out_instances, v_pos, wall_basis, v_suf,
				bool(vdict.get("contraventanas", false)),
				bool(vdict.get("alfeizar", true)),
				bool(vdict.get("balcon", false)),
				v_scale,
				bool(vdict.get("reja", false)),
				bool(vdict.get("macetero", false)),
				str(vdict.get("balcon_modelo", rule.get("balcon_modelo", "barandilla_balcon_sola")))
			)

	# 3. Patron regular de ventanas por plantas sobre el plano del muro.
	var win_spec: String = str(rule.get("ventanas", ""))
	if win_spec.is_empty():
		return
	var win_suffix: String = _resolve_window_suffix(win_spec, catalog)
	var w_scale: Vector2 = _parse_vec2_scale(rule.get("escala_vano", [1.0, 1.0]))
	var use_shutters: bool = bool(rule.get("contraventanas", false)) and win_suffix != "arco" and catalog.has_model_fast("contraventanas_vano_%s" % win_suffix)
	var use_balcony: bool = bool(rule.get("balcon", false)) and not is_exposed_medianera
	var use_sill: bool = bool(rule.get("alfeizar", true))
	var use_reja_pb: bool = bool(rule.get("reja_pb", false))
	var use_macetero: bool = bool(rule.get("macetero", false))
	var balcon_model: String = str(rule.get("balcon_modelo", "barandilla_balcon_sola"))
	var balcony_step: int = maxi(1, int(rule.get("balcon_cada_pisos", 1)))
	var galeria_mode: String = str(rule.get("galeria_mode", ""))
	if is_exposed_medianera or not catalog.has_model_fast("galeria_santander"):
		galeria_mode = ""

	var corner_margin: float = float(rule.get("margen_lateral_m", 0.30 if (is_auto and width_m < 2.4) else (clampf(0.42 + 0.015 * width_m, 0.44, 0.72) if is_auto else 0.90)))
	if is_auto:
		if width_m < 2.25:
			win_suffix = "s"
			use_shutters = false
			use_balcony = false
			galeria_mode = ""
		elif width_m < 3.25 and win_suffix in ["l", "arco"]:
			win_suffix = "m"
			use_shutters = use_shutters and catalog.has_model_fast("contraventanas_vano_m")

	var frame_sz: Vector3 = catalog.get_piece_size_fast("marco_vano_%s" % win_suffix)
	var frame_w: float = frame_sz.x * w_scale.x
	var win_h: float = frame_sz.y * w_scale.y
	var shut_w: float = catalog.get_piece_size_fast("contraventanas_vano_%s" % win_suffix).x * w_scale.x if use_shutters else 0.0
	var balc_w: float = catalog.get_piece_size_fast(balcon_model).x * w_scale.x if (use_balcony and catalog.has_model_fast(balcon_model)) else 0.0
	var gal_sz: Vector3 = catalog.get_piece_size_fast("galeria_santander") if not galeria_mode.is_empty() else Vector3.ZERO

	if is_auto:
		if use_shutters and shut_w > width_m - 2.0 * corner_margin:
			use_shutters = false
			shut_w = 0.0
		if use_balcony and balc_w > width_m - 2.0 * corner_margin:
			use_balcony = false
			balc_w = 0.0
		if not galeria_mode.is_empty() and gal_sz.x > width_m - 2.0 * corner_margin:
			galeria_mode = ""

	var elem_w: float = maxf(frame_w, maxf(shut_w, balc_w))
	var bay_spacing: float = float(rule.get("separacion_vanos_m", 2.8 if win_suffix != "l" else 3.15))

	var num_bays: int = 1
	var total_span: float = 0.0
	if rule.has("margen_lateral_m") and not is_auto:
		var side_margin_m: float = float(rule["margen_lateral_m"])
		var usable_m: float = width_m - 2.0 * side_margin_m
		if usable_m < 0.0:
			return
		num_bays = maxi(1, int(floor(usable_m / maxf(bay_spacing, 1.5))) + 1)
		total_span = float(num_bays - 1) * bay_spacing if num_bays > 1 else 0.0
		if total_span > usable_m and num_bays > 1:
			bay_spacing = usable_m / float(num_bays - 1)
			total_span = usable_m
	else:
		var usable_span: float = width_m - 2.0 * corner_margin - elem_w
		if usable_span < -0.04:
			# Fallback con solo marco sin accesorios si aun cabe en fachada estrecha
			use_shutters = false
			use_balcony = false
			galeria_mode = ""
			elem_w = frame_w
			usable_span = width_m - 2.0 * corner_margin - elem_w
			if usable_span < -0.02:
				return
		if usable_span >= 0.15:
			var min_spacing: float = maxf(elem_w + 0.42, 1.95 if win_suffix == "s" else 2.25)
			var target_spacing: float = maxf(bay_spacing, min_spacing)
			var ideal_bays: int = int(round(usable_span / target_spacing)) + 1
			var max_bays: int = int(floor(usable_span / min_spacing)) + 1
			num_bays = clampi(ideal_bays, 1, maxi(1, max_bays))
			if num_bays > 1:
				var actual_spacing: float = clampf(usable_span / float(num_bays - 1), min_spacing, target_spacing * 1.18)
				bay_spacing = actual_spacing
				total_span = float(num_bays - 1) * actual_spacing
			else:
				total_span = 0.0

	if is_auto and num_bays >= 2:
		var gal_ok: bool = (not galeria_mode.is_empty()) and (gal_sz.x <= bay_spacing - 0.25)
		if not gal_ok:
			galeria_mode = ""
	elif is_auto:
		galeria_mode = ""

	var has_explicit_floor_h: bool = rule.has("altura_planta_m")
	var explicit_floor_h: float = float(rule.get("altura_planta_m", 3.1))
	var sill_h_above_floor: float = float(rule.get("altura_antepecho_m", 0.92))
	var start_floor: int = int(rule.get("planta_inicial", 1 if (not pb_tipo.is_empty() or has_pb_bays or floors >= 2) else 0))
	if is_auto and not has_pb_bays and pb_tipo.is_empty() and not is_exposed_medianera and y_ground_min < base_y - 2.65:
		start_floor = mini(start_floor, -1)
	elif is_auto and not has_pb_bays and pb_tipo.is_empty() and not is_exposed_medianera and floors >= 2 and bool(rule.get("ventanas_pb_si_libre", false)):
		start_floor = mini(start_floor, 0)

	for fl in range(start_floor, floors):
		var floor_y: float
		if has_explicit_floor_h:
			floor_y = base_y + float(fl) * explicit_floor_h
		elif fl < 0:
			floor_y = base_y + float(fl) * upper_h
		elif fl == 0:
			floor_y = base_y
		else:
			floor_y = base_y + ground_h + float(fl - 1) * upper_h

		var sill_y: float = floor_y + sill_h_above_floor
		if sill_y < min_opening_y:
			continue
		if sill_y + win_h + 0.16 > top_y:
			break
		var put_balcony_row: bool = use_balcony and fl >= 1 and ((fl - maxi(start_floor, 1)) % balcony_step == 0)

		for b_i in range(num_bays):
			var u: float = -0.5 * total_span + float(b_i) * bay_spacing
			var w2: Vector2 = mid_w + Vector2(axis_x.x, axis_x.z) * u
			var g_here: float = float(height_sampler.call(w2.x, w2.y))
			if sill_y < g_here + 0.45:
				continue

			var is_gal_bay: bool = false
			if fl >= 1 and not galeria_mode.is_empty():
				if galeria_mode == "center" and num_bays >= 3 and (num_bays % 2 == 1) and b_i == int(num_bays / 2):
					is_gal_bay = true
				elif galeria_mode == "edges" and num_bays >= 4 and (b_i == 0 or b_i == num_bays - 1):
					is_gal_bay = true

			if is_gal_bay:
				var gal_y: float = floor_y + 0.12
				if gal_y >= min_opening_y and gal_y >= g_here + 0.15 and gal_y + gal_sz.y <= top_y - 0.10:
					if absf(u) + 0.5 * gal_sz.x <= 0.5 * width_m - corner_margin + 0.05:
						if not occ_fn.is_valid() or not bool(occ_fn.call(w2, axis_x, axis_z, 0.5 * gal_sz.x, gal_y, gal_y + gal_sz.y)):
							var gal_pos: Vector3 = Vector3(w2.x, gal_y, w2.y) + axis_z * z_plane
							_add_instance(out_instances, "galeria_santander", Transform3D(wall_basis, gal_pos))
							continue

			var half_chk: float = 0.5 * (elem_w if put_balcony_row or use_shutters else frame_w)
			if is_auto and absf(u) + half_chk > 0.5 * width_m - corner_margin + 0.04:
				continue
			if occ_fn.is_valid() and bool(occ_fn.call(w2, axis_x, axis_z, half_chk, sill_y - 0.06, sill_y + win_h + 0.10)):
				continue

			var pos: Vector3 = Vector3(w2.x, sill_y, w2.y) + axis_z * z_plane
			var put_reja: bool = use_reja_pb and (fl <= 0 or sill_y < g_here + 2.4) and not put_balcony_row
			var put_planter: bool = use_macetero and ((b_i + fl) % 2 == 0)
			_place_window_unit(
				catalog, out_instances, pos, wall_basis, win_suffix,
				use_shutters, use_sill and not put_balcony_row, put_balcony_row, w_scale,
				put_reja, put_planter, balcon_model
			)


static func _place_window_unit(
	catalog: AssetCatalog,
	out_instances: Dictionary,
	opening_bottom_center_world: Vector3,
	wall_basis: Basis,
	suffix: String,
	use_shutters: bool,
	use_sill: bool,
	use_balcony: bool,
	scale_xy: Vector2,
	use_reja: bool = false,
	use_macetero: bool = false,
	balcon_model: String = "barandilla_balcon_sola"
) -> void:
	var frame_id: String = "marco_vano_%s" % suffix
	var glass_id: String = "vidrio_vano_%s" % suffix
	var shutter_id: String = "contraventanas_vano_%s" % suffix
	var scaled_basis := wall_basis.scaled(Vector3(scale_xy.x, scale_xy.y, 1.0))
	var xf := Transform3D(scaled_basis, opening_bottom_center_world)

	if catalog.has_model_fast(frame_id):
		_add_instance(out_instances, frame_id, xf)
	if catalog.has_model_fast(glass_id):
		_add_instance(out_instances, glass_id, xf)
	if use_shutters and suffix != "arco" and catalog.has_model_fast(shutter_id):
		_add_instance(out_instances, shutter_id, xf)
	if use_sill and catalog.has_model_fast("alfeizar_generico"):
		var sill_h: float = catalog.get_piece_size_fast("alfeizar_generico").y
		var sill_xf := Transform3D(wall_basis.scaled(Vector3(scale_xy.x, 1.0, 1.0)), opening_bottom_center_world + Vector3(0.0, -sill_h, 0.0))
		_add_instance(out_instances, "alfeizar_generico", sill_xf)
	if use_reja and suffix != "arco" and catalog.has_model_fast("reja_vano_m"):
		var reja_min_y: float = 0.077
		var rmeta: Dictionary = catalog.get_piece_meta_fast("reja_vano_m")
		if rmeta.has("min"):
			reja_min_y = float((rmeta["min"] as Vector3).y)
		var reja_xf := Transform3D(wall_basis.scaled(Vector3(scale_xy.x, scale_xy.y, 1.0)), opening_bottom_center_world + Vector3(0.0, -reja_min_y, 0.0))
		_add_instance(out_instances, "reja_vano_m", reja_xf)
	if use_balcony:
		var b_id: String = balcon_model if (not balcon_model.is_empty() and catalog.has_model_fast(balcon_model)) else "barandilla_balcon_sola"
		if catalog.has_model_fast(b_id):
			var bmeta: Dictionary = catalog.get_piece_meta_fast(b_id)
			var b_min_y: float = float((bmeta["min"] as Vector3).y) if bmeta.has("min") else 0.095
			var balc_xf := Transform3D(wall_basis.scaled(Vector3(scale_xy.x, 1.0, 1.0)), opening_bottom_center_world + Vector3(0.0, -b_min_y, 0.0))
			_add_instance(out_instances, b_id, balc_xf)
	if use_macetero and catalog.has_model_fast("macetero_ventana_lineal"):
		var m_xf := Transform3D(wall_basis, opening_bottom_center_world + Vector3(0.0, 0.02, 0.0) + wall_basis.z * 0.05)
		_add_instance(out_instances, "macetero_ventana_lineal", m_xf)


static func flush_wall_quad_batches(wall_quads: Dictionary, out_overlay_meshes: Array) -> void:
	var keys: Array = wall_quads.keys()
	keys.sort()
	for k_v in keys:
		var batch: Dictionary = wall_quads[k_v] as Dictionary
		var pts: Array = batch["pts"] as Array
		var nrms: Array = batch["nrms"] as Array
		var uvs: Array = batch["uvs"] as Array
		var cols: Array = batch["cols"] as Array
		if pts.is_empty():
			continue
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in range(pts.size()):
			st.set_color(cols[i] as Color)
			st.set_normal(nrms[i] as Vector3)
			st.set_uv(uvs[i] as Vector2)
			st.add_vertex(pts[i] as Vector3)
		var q_count: int = int(pts.size() / 4)
		for qi in range(q_count):
			var base: int = qi * 4
			st.add_index(base)
			st.add_index(base + 3)
			st.add_index(base + 2)
			st.add_index(base)
			st.add_index(base + 2)
			st.add_index(base + 1)
		st.generate_tangents()
		var mesh := st.commit()
		var mat: Material = batch.get("mat") as Material
		if mat != null and mesh.get_surface_count() > 0:
			mesh.surface_set_material(0, mat)
		out_overlay_meshes.append(mesh)


static func _emit_or_batch_quad(
	origin: Vector3,
	axis_x: Vector3,
	axis_z: Vector3,
	u0: float,
	y_bot0: float,
	u1: float,
	y_bot1: float,
	y_top0: float,
	y_top1: float,
	mat: Material,
	batch_key: String,
	out_wall_quads: Variant,
	out_overlay_meshes: Array,
	quad_color: Color = Color.WHITE
) -> void:
	if out_wall_quads is Dictionary:
		var p0: Vector3 = origin + axis_x * u0 + Vector3(0.0, y_bot0, 0.0)
		var p1: Vector3 = origin + axis_x * u1 + Vector3(0.0, y_bot1, 0.0)
		var p2: Vector3 = origin + axis_x * u1 + Vector3(0.0, y_top1, 0.0)
		var p3: Vector3 = origin + axis_x * u0 + Vector3(0.0, y_top0, 0.0)
		var gx: int = int(floor(origin.x / 125.0))
		var gz: int = int(floor(origin.z / 125.0))
		var cell_batch_key: String = "%s|%d_%d" % [batch_key, gx, gz]
		var dict := out_wall_quads as Dictionary
		if not dict.has(cell_batch_key):
			dict[cell_batch_key] = {"mat": mat, "pts": [], "nrms": [], "uvs": [], "cols": []}
		var b: Dictionary = dict[cell_batch_key] as Dictionary
		var b_pts: Array = b["pts"] as Array
		var b_nrms: Array = b["nrms"] as Array
		var b_uvs: Array = b["uvs"] as Array
		var b_cols: Array = b["cols"] as Array
		b_pts.append_array([p0, p1, p2, p3])
		b_nrms.append_array([axis_z, axis_z, axis_z, axis_z])
		b_uvs.append_array([
			Vector2(0.0, -y_bot0),
			Vector2(u1 - u0, -y_bot1),
			Vector2(u1 - u0, -y_top1),
			Vector2(0.0, -y_top0),
		])
		b_cols.append_array([quad_color, quad_color, quad_color, quad_color])
	else:
		var mesh := _make_quad_mesh(origin, axis_x, axis_z, u0, y_bot0, u1, y_bot1, y_top0, y_top1, mat)
		if mesh != null:
			out_overlay_meshes.append(mesh)


static func _resolve_window_suffix(win_spec: String, catalog: AssetCatalog) -> String:
	var clean: String = win_spec.strip_edges().to_lower()
	for pref in PackedStringArray(["marco_vano_", "ventanas_", "ventana_", "vano_"]):
		if clean.begins_with(pref):
			clean = clean.substr(pref.length())
			break
	if not clean.is_empty() and catalog != null and catalog.has_model_fast("marco_vano_" + clean):
		return clean
	return _parse_window_suffix(win_spec)


static func _parse_window_suffix(win_spec: String) -> String:
	var low: String = win_spec.to_lower()
	if low.ends_with("_s") or low == "s":
		return "s"
	if low.ends_with("_l") or low == "l":
		return "l"
	if low.ends_with("_arco") or low == "arco":
		return "arco"
	return "m"


static func _parse_vec2_scale(raw: Variant) -> Vector2:
	if raw is float or raw is int:
		var s: float = maxf(float(raw), 0.2)
		return Vector2(s, s)
	if raw is Array and (raw as Array).size() >= 2:
		var a: Array = raw as Array
		return Vector2(maxf(float(a[0]), 0.2), maxf(float(a[1]), 0.2))
	return Vector2.ONE


static func _add_instance(out_instances: Dictionary, model_id: String, xf: Transform3D) -> void:
	if not out_instances.has(model_id):
		out_instances[model_id] = []
	(out_instances[model_id] as Array).append(xf)


static func _make_quad_mesh(
	origin: Vector3,
	axis_x: Vector3,
	axis_z: Vector3,
	u0: float,
	y_bot0: float,
	u1: float,
	y_bot1: float,
	y_top0: float,
	y_top1: float,
	mat: Material
) -> ArrayMesh:
	var p0: Vector3 = origin + axis_x * u0 + Vector3(0.0, y_bot0, 0.0)
	var p1: Vector3 = origin + axis_x * u1 + Vector3(0.0, y_bot1, 0.0)
	var p2: Vector3 = origin + axis_x * u1 + Vector3(0.0, y_top1, 0.0)
	var p3: Vector3 = origin + axis_x * u0 + Vector3(0.0, y_top0, 0.0)

	var pts: Array[Vector3] = [p0, p3, p2, p0, p2, p1]
	var uvs: Array[Vector2] = [
		Vector2(0.0, -y_bot0),
		Vector2(0.0, -y_top0),
		Vector2(u1 - u0, -y_top1),
		Vector2(0.0, -y_bot0),
		Vector2(u1 - u0, -y_top1),
		Vector2(u1 - u0, -y_bot1),
	]
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(6):
		st.set_normal(axis_z)
		st.set_uv(uvs[i])
		st.add_vertex(pts[i])
	st.generate_tangents()
	var mesh := st.commit()
	if mat != null and mesh.get_surface_count() > 0:
		mesh.surface_set_material(0, mat)
	return mesh
