extends Node3D
## Shows the style samples one at a time. Keys 1-8: style; Z X C: from above, street, corner; E: evening light.
## Photos: godot --path . -- --shots=<dir> [--styles=suburb,village] [--views=street] [--evening]

const VIEWS := ["aerial", "street", "corner"]

var styles: Array = []
var current: Dictionary = {}
var model: Node3D
var env := Environment.new()
var sky_mat := ShaderMaterial.new()
var sun := DirectionalLight3D.new()
var floor_mesh := MeshInstance3D.new()
var evening := false
@onready var cam: Camera3D = $Camera


func _ready() -> void:
	styles = JSON.parse_string(FileAccess.get_file_as_string("res://models/styles.json"))
	_setup_light()
	var opts := {}
	for a in OS.get_cmdline_user_args():
		opts[a.get_slice("=", 0)] = a.get_slice("=", 1) if "=" in a else ""
	evening = opts.has("--evening")
	if opts.has("--shots"):
		_shots(opts)
	else:
		_open(styles[0].name)


func _unhandled_key_input(e: InputEvent) -> void:
	if not e.pressed or e.echo:
		return
	var n: int = e.keycode - KEY_1
	if n >= 0 and n < styles.size():
		_open(styles[n].name)
	elif e.keycode in [KEY_Z, KEY_X, KEY_C]:
		_view(VIEWS[[KEY_Z, KEY_X, KEY_C].find(e.keycode)])
	elif e.keycode == KEY_E:
		evening = not evening
		_light()


func _setup_light() -> void:
	sky_mat.shader = preload("res://import/sky.gdshader")
	sky_mat.set_shader_parameter("cloud_coverage", 0.35)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 1.4
	env.ssao_intensity = 1.6
	env.ssil_enabled = true
	env.glow_enabled = true
	env.glow_intensity = 0.3
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.1
	env.adjustment_saturation = 1.12
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 320.0
	sun.directional_shadow_blend_splits = true
	sun.shadow_normal_bias = 1.2
	sun.shadow_bias = 0.04
	sun.light_angular_distance = 0.5
	add_child(sun)
	var plane := PlaneMesh.new()
	plane.size = Vector2(6000, 6000)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.56, 0.54, 0.50)
	mat.roughness = 1.0
	plane.material = mat
	floor_mesh.mesh = plane
	add_child(floor_mesh)


func _open(style: String) -> void:
	for s in styles:
		if s.name == style:
			current = s
	if model:
		model.free()
	var t := Time.get_ticks_msec()
	model = (load("res://models/%s.glb" % style) as PackedScene).instantiate()
	add_child(model)
	floor_mesh.position.y = -4.6
	_light()
	_view("aerial")
	print("%s: loaded in %d ms" % [style, Time.get_ticks_msec() - t])


func _light() -> void:
	var a := deg_to_rad(float(current.get("sun", 0.0)))
	var h := deg_to_rad(14.0 if evening else 42.0)
	var dir := Vector3(cos(a) * cos(h), sin(h), -sin(a) * cos(h))
	sun.look_at_from_position(Vector3.ZERO, -dir)
	sun.light_energy = 2.4 if evening else 2.8
	sun.light_color = Color(1.0, 0.72, 0.48) if evening else Color(1.0, 0.95, 0.88)
	env.tonemap_exposure = 1.25 if evening else 1.1
	sky_mat.set_shader_parameter("sun_dir", dir)


## the cameras of the style file (Blender axes, lens in mm on a 36 mm wide sensor)
func _view(view: String) -> void:
	var v: Array = current.shots[view]
	var p := Vector3(v[0][0], v[0][2], -v[0][1])
	var t := Vector3(v[1][0], v[1][2], -v[1][1])
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.fov = rad_to_deg(2.0 * atan(18.0 / float(v[2])))
	cam.far = 6000.0
	cam.jump_to(p, t)


func _shots(opts: Dictionary) -> void:
	var dir: String = opts["--shots"]
	DirAccess.make_dir_recursive_absolute(dir)
	var names: Array = opts["--styles"].split(",") if opts.has("--styles") else styles.map(func(s): return s.name)
	var views: Array = opts["--views"].split(",") if opts.has("--views") else VIEWS
	for n in names:
		_open(n)
		for v in views:
			_view(v)
			for f in 6:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/%s_%s%s.png" % [dir, n, v, "_evening" if evening else ""])
			print("%s %s: %d draw calls, %.2f M triangles, %.0f MB textures, %.0f MB buffers" % [n, v,
				Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
				Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1.0e6,
				Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1.0e6,
				Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1.0e6])
	get_tree().quit()
