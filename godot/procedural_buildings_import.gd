@tool
extends EditorScenePostImport
## Import script for the generated GLBs (out/*.glb). In Godot: select the .glb, Import dock ->
## "Import Script" = this file -> Reimport.
##
## Every LOD object is named <Name>_LOD<n> and carries glTF extras  lod_group / lod / lod_range
## (Godot keeps them as node metadata "extras"). This script turns them into visibility ranges, so
## each building / prop category switches level by camera distance with no extra runtime code.
## The table below mirrors blender/lod.py (used when the extras are missing).
##
## Facade kit pieces (windows, balconies, blinds, ...) come as one node per piece under
## B_<ref>_kits_LOD<n>; the children sharing a mesh are merged into one MultiMeshInstance3D
## (one draw call per kit and building instead of one per window). Same for the street props
## under Props_<Category>_LOD<n>.

const RANGES := {
	"Buildings": [[0, 70], [70, 260], [260, 4000]],
	"Trees": [[0, 45], [45, 170], [170, 900]],
	"Lamps": [[0, 35], [35, 140], [140, 450]],
	"Medium": [[0, 35], [35, 110], [110, 300]],
	"Small": [[0, 25], [25, 70]],
}
const FADE_MARGIN := 4.0   # metres of cross-fade between levels (dithered, no extra draw calls)


func _post_import(scene: Node) -> Object:
	var merged := 0
	var holder_re := RegEx.new()
	holder_re.compile("(_kits_LOD\\d|^Props_[A-Za-z]+_LOD\\d)$")
	for holder in scene.find_children("*_LOD*", "", true, false):
		if is_instance_valid(holder) and holder_re.search(holder.name) != null:
			merged += _to_multimesh(holder)
	var n := 0
	for node in scene.find_children("*_LOD*", "", true, false):
		if is_instance_valid(node):
			n += _apply(node)
	print("procedural_buildings_import: %d kit nodes merged into MultiMeshes, LOD ranges on %d nodes" % [merged, n])
	return scene


func _to_multimesh(holder: Node) -> int:
	var by_mesh := {}
	for c in holder.get_children():
		if c is MeshInstance3D and (c as MeshInstance3D).mesh != null:
			var mi := c as MeshInstance3D
			if not by_mesh.has(mi.mesh):
				by_mesh[mi.mesh] = []
			by_mesh[mi.mesh].append(mi)
	var count := 0
	var k := 0
	for mesh in by_mesh:
		var list: Array = by_mesh[mesh]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, (list[i] as MeshInstance3D).transform)
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "%s_mm%d" % [holder.name, k]
		mmi.multimesh = mm
		holder.add_child(mmi)
		mmi.owner = holder.owner if holder.owner != null else holder
		for n in list:
			holder.remove_child(n)
			n.free()
		count += list.size()
		k += 1
	return count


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
