class_name TunnelWater
extends RefCounted
## Authored dry corridors are shared by the sea mesh and vehicle water physics.

static func load_regions(world_dir: String) -> Array[PackedVector2Array]:
	var regions: Array[PackedVector2Array] = []
	var path := world_dir.path_join("tunnel_dry_areas.json")
	if not FileAccess.file_exists(path):
		return regions
	var data: Variant = WorldDataLoader.load_json(path)
	if not data is Dictionary:
		return regions
	for polygons: Array in data.get("sites", {}).values():
		for polygon: Array in polygons:
			var points := PackedVector2Array()
			for p: Array in polygon:
				points.append(Vector2(float(p[0]),float(p[1])))
			if points.size() >= 3:
				regions.append(points)
	return regions


static func contains(pos: Vector2, regions: Array[PackedVector2Array]) -> bool:
	for polygon: PackedVector2Array in regions:
		if Geometry2D.is_point_in_polygon(pos,polygon):
			return true
	return false
