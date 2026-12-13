@tool
extends EditorScenePostImport
## Import script for the generated GLBs (out/*.glb). In Godot: select the .glb, Import dock ->
## "Import Script" = this file -> Reimport.
##
## Every LOD object is named <Name>_LOD<n> and carries glTF extras  lod_group / lod / lod_range
## (Godot keeps them as node metadata "extras"). This script turns them into visibility ranges, so
## each building / prop category switches level by camera distance with no extra runtime code.
## The table below mirrors blender/lod.py (used when the extras are missing).

const RANGES := {
	"Buildings": [[0, 70], [70, 260], [260, 4000]],
	"Trees": [[0, 45], [45, 170], [170, 900]],
	"Lamps": [[0, 35], [35, 140], [140, 450]],
	"Medium": [[0, 35], [35, 110], [110, 300]],
	"Small": [[0, 25], [25, 70]],
}
const FADE_MARGIN := 4.0   # metres of cross-fade between levels (dithered, no extra draw calls)


func _post_import(scene: Node) -> Object:
	var n := 0
	for node in scene.find_children("*_LOD*", "", true, false):
		n += _apply(node)
	print("procedural_buildings_import: LOD ranges on %d nodes" % n)
	return scene


func _apply(node: Node) -> int:
	var re := RegEx.new()
	re.compile("^(.*)_LOD(\\d)$")
	var m := re.search(node.name)
	if m == null:
		return 0
	var lod := int(m.get_string(2))
	var group := ""
	var rng := []
	var extras = node.get_meta("extras", {})
	if extras is Dictionary:
		group = extras.get("lod_group", "")
		rng = extras.get("lod_range", [])
	if group == "":
		var base := m.get_string(1)
		group = "Buildings" if base.begins_with("B_") else base.trim_prefix("Props_")
	if rng.size() != 2 and RANGES.has(group) and lod < RANGES[group].size():
		rng = RANGES[group][lod]
	if rng.size() != 2:
		return 0
	var count := 0
	var targets: Array = [node]
	targets.append_array(node.find_children("*", "GeometryInstance3D", true, false))
	for t in targets:
		if t is GeometryInstance3D:
			var g := t as GeometryInstance3D
			g.visibility_range_begin = float(rng[0])
			g.visibility_range_end = float(rng[1])
			g.visibility_range_begin_margin = FADE_MARGIN if rng[0] > 0 else 0.0
			g.visibility_range_end_margin = FADE_MARGIN
			g.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
			if lod >= 2 or (group == "Small" and lod >= 1):
				g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # far levels: no shadow pass
			count += 1
	return count
