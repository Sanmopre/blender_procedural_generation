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
##
## Godot measures a visibility range from the centre of the node's bounds. So:
##  * a building's kit MultiMeshes get the bounds of the building's own LOD mesh (custom_aabb): the
##    facade pieces switch exactly together with the wall shell, whose window openings they fill
##    (otherwise you would see through empty openings);
##  * street props are grouped by mesh *and* by a 32 m ground cell, so trees spread over the whole
##    site do not all switch from one far-away centre.
## Levels switch without dithered cross-fades (and without hysteresis, see FADE_MARGIN): a dithered fade
## makes both levels half see-through while it lasts.
##
## Disable Godot's automatic mesh LOD for these files (Import dock -> Meshes -> Generate LODs off):
## the GLB already has its own levels, and the automatic decimation distorts the building meshes
## (holes, swimming textures).
##
## Import with a real renderer (the editor, or "godot --path <project> --import" WITHOUT
## --headless): the headless dummy renderer does not keep MultiMesh transforms (every instance
## would land at the origin), so under --headless the pieces stay plain MeshInstance3D nodes.

const RANGES := {
	"Buildings": [[0, 70], [70, 180], [180, 500], [500, 4000]],
	"Trees": [[0, 45], [45, 170], [170, 12000]],
	"Lamps": [[0, 35], [35, 140], [140, 450]],
	"Medium": [[0, 35], [35, 110], [110, 300]],
	"Street": [[0, 45], [45, 140], [140, 600]],
	"Small": [[0, 25], [25, 70]],
}
# No hysteresis: with a margin, a level seen for the first time between (begin - margin) and (begin + margin)
# is not shown, and neither is the level before it, so whole buildings were missing from still pictures.
const FADE_MARGIN := 0.0
const CELL := 32.0         # MultiMesh grouping cell (m)


func _post_import(scene: Node) -> Object:
	var merged := 0
	var headless := DisplayServer.get_name() == "headless"
	if headless:
		push_warning("procedural_buildings_import: headless import, kit pieces left as MeshInstance3D (MultiMesh needs a real renderer)")
	var holder_re := RegEx.new()
	holder_re.compile("(_kits_LOD\\d|^Props_[A-Za-z]+_LOD\\d)$")
	for holder in scene.find_children("*_LOD*", "", true, false):
		if not headless and is_instance_valid(holder) and holder_re.search(holder.name) != null:
			merged += _to_multimesh(holder)
	var n := 0
	for node in scene.find_children("*_LOD*", "", true, false):
		if is_instance_valid(node):
			n += _apply(node)
	print("procedural_buildings_import: %d kit nodes merged into MultiMeshes, LOD ranges on %d nodes" % [merged, n])
	return scene


func _to_multimesh(holder: Node) -> int:
	var by_mesh := {}
	var is_kits := String(holder.name).begins_with("B_") and String(holder.name).contains("_kits_LOD")
	var shell_aabb := AABB()
	var has_shell := false
	if is_kits and holder is Node3D:
		# the sibling wall shell of the same level: B_<ref>_kits_LOD<n> -> B_<ref>_LOD<n>
		var shell := holder.get_parent().get_node_or_null(String(holder.name).replace("_kits_LOD", "_LOD")) as MeshInstance3D
		if shell and shell.mesh:
			shell_aabb = (holder as Node3D).transform.affine_inverse() * shell.transform * shell.mesh.get_aabb().grow(1.5)   # + balconies, awnings
			has_shell = true
	for c in holder.get_children():
		if c is MeshInstance3D and (c as MeshInstance3D).mesh != null:
			var mi := c as MeshInstance3D
			var o := mi.transform.origin
			var key := [mi.mesh, 0, 0] if is_kits else [mi.mesh, floori(o.x / CELL), floori(o.z / CELL)]
			if not by_mesh.has(key):
				by_mesh[key] = []
			by_mesh[key].append(mi)
	var count := 0
	var k := 0
	for key in by_mesh:
		var list: Array = by_mesh[key]
		var mesh: Mesh = key[0]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, (list[i] as MeshInstance3D).transform)
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "%s_mm%d" % [holder.name, k]
		mmi.multimesh = mm
		if has_shell:
			mmi.custom_aabb = shell_aabb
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
			g.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
			if lod >= 2 or (group == "Small" and lod >= 1):
				g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF   # far levels: no shadow pass
			count += 1
	return count
