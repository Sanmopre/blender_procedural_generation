@tool
extends Node3D
## Huelva demo: lighting, sky, time of day, backdrop materials and the screenshot tour.
## Runs in the editor too (@tool), so the scene looks the same while editing.

const LATITUDE := 37.2568
const LONGITUDE := -6.9505
const UTC_OFFSET := 2.0            # CEST

@export_range(0.0, 24.0, 0.05) var clock_time := 19.0:   # local clock (CEST)
	set(v):
		clock_time = fposmod(v, 24.0)
		if is_node_ready():
			_update_sun()
@export_range(1, 365) var day_of_year := 166:               # mid June
	set(v):
		day_of_year = v
		if is_node_ready():
			_update_sun()
@export_range(0.0, 1.0) var cloud_coverage := 0.42:
	set(v):
		cloud_coverage = v
		if sky_mat:
			sky_mat.set_shader_parameter("cloud_coverage", v)
@export var time_flow := 0.0                                # game hours per real second (0 = frozen)
@export var wind := Vector2(0.006, 0.0025)                  # cloud drift (sky units / s)

var env: Environment
var sky_mat: ShaderMaterial
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var cloud_offset := Vector2.ZERO
var sun_vec := Vector3.UP
var quality := 2                                             # 0 = fast, 1 = high, 2 = ultra (default)
var city_mats: Array[ShaderMaterial] = []
var lamp_lights: Array[OmniLight3D] = []
var lamp_glass: Array[StandardMaterial3D] = []

var BOOKMARKS := [
	# name, camera position, look-at target  (metres; x = east, y = up, z = south; origin = site centre)
	["Plaza de las Monjas", Vector3(-38.0, 1.75, -6.0), Vector3(-70.0, 4.0, -45.0)],
	["Calle Arquitecto Pérez Carasa", Vector3(-59.0, 0.25, 51.1), Vector3(31.9, -0.6, 107.6)],
	["Over the rooftops", Vector3(95.0, 38.0, 80.0), Vector3(-30.0, 2.0, -25.0)],
	["Old town from above", Vector3(-185.0, 105.0, 185.0), Vector3(0.0, 0.0, 0.0)],
	["Huelva and the Odiel", Vector3(1300.0, 520.0, 900.0), Vector3(-700.0, 0.0, -300.0)],
	["Sunset over the estuary", Vector3(160.0, 70.0, -60.0), Vector3(-2500.0, 0.0, 300.0)],
]


func _ready() -> void:
	_setup_environment()
	_setup_lights()
	_setup_backdrop()
	_update_sun()
	if not Engine.is_editor_hint():
		_setup_lamps()
		set_quality(quality)
		_update_sun()
		get_node("Camera").jump_to(BOOKMARKS[2][1], BOOKMARKS[2][2])
		var shots: Array[String] = []
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--shot="):
				shots.append(a.get_slice("=", 1))
		if shots.size() > 0:
			_shots(shots)
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--tour"):
				_tour(a.get_slice("=", 1) if "=" in a else "user://tour")
			elif a.begins_with("--fly"):
				_fly(a.get_slice("=", 1) if "=" in a else "user://fly")
			elif a.begins_with("--flicker"):
				_flicker_test(a.get_slice("=", 1) if "=" in a else "user://flicker")


func _process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	if time_flow != 0.0:
		clock_time += delta * time_flow
	cloud_offset += wind * delta
	sky_mat.set_shader_parameter("cloud_offset", cloud_offset)


# ------------------------------------------------------------------ environment
func _setup_environment() -> void:
	var we: WorldEnvironment = get_node_or_null("WorldEnvironment")
	if we == null:
		we = WorldEnvironment.new()
		we.name = "WorldEnvironment"
		add_child(we)
	env = Environment.new()
	sky_mat = ShaderMaterial.new()
	sky_mat.shader = preload("res://shaders/sky.gdshader")
	sky_mat.set_shader_parameter("cloud_coverage", cloud_coverage)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 1.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY

	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 0.95
	env.tonemap_white = 6.0

	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.6
	env.ssao_power = 1.4
	env.ssao_detail = 0.6
	env.ssil_enabled = true
	env.ssil_radius = 4.0
	env.ssil_intensity = 0.8
	env.ssr_enabled = true
	env.ssr_max_steps = 96
	env.ssr_fade_in = 0.1
	env.ssr_fade_out = 2.0

	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_strength = 1.0
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.1
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT

	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_density = 0.00006
	env.fog_aerial_perspective = 0.25
	env.fog_sky_affect = 0.25
	env.fog_sun_scatter = 0.35
	env.fog_height = 20.0                  # thinner with altitude: clearer views from high up
	env.fog_height_density = 0.004

	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.0005
	env.volumetric_fog_albedo = Color(0.9, 0.9, 0.95)
	env.volumetric_fog_anisotropy = 0.65
	env.volumetric_fog_length = 220.0
	env.volumetric_fog_detail_spread = 1.6
	env.volumetric_fog_sky_affect = 0.0
	env.volumetric_fog_ambient_inject = 0.05

	env.adjustment_enabled = true
	env.adjustment_contrast = 1.06
	env.adjustment_saturation = 1.08
	we.environment = env

	var cam_attr := CameraAttributesPractical.new()
	we.camera_attributes = cam_attr


func _setup_lights() -> void:
	sun = get_node_or_null("Sun")
	if sun == null:
		sun = DirectionalLight3D.new()
		sun.name = "Sun"
		add_child(sun)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 700.0
	sun.directional_shadow_split_1 = 0.04
	sun.directional_shadow_split_2 = 0.12
	sun.directional_shadow_split_3 = 0.35
	sun.directional_shadow_blend_splits = true
	sun.directional_shadow_fade_start = 0.85
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	sun.light_angular_distance = 0.6
	sun.shadow_blur = 1.0
	sun.light_volumetric_fog_energy = 1.0

	moon = get_node_or_null("Moon")
	if moon == null:
		moon = DirectionalLight3D.new()
		moon.name = "Moon"
		add_child(moon)
	moon.shadow_enabled = true
	moon.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	moon.directional_shadow_max_distance = 300.0
	moon.light_color = Color(0.62, 0.72, 1.0)
	moon.light_angular_distance = 0.5
	moon.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY


func _setup_backdrop() -> void:
	var bd := get_node_or_null("Backdrop")
	if bd == null:
		return
	var ortho: Texture2D = load("res://backdrop/ortho.jpg")
	var terrain := ShaderMaterial.new()
	terrain.shader = preload("res://shaders/terrain.gdshader")
	terrain.set_shader_parameter("ortho", ortho)
	var far := terrain.duplicate() as ShaderMaterial
	far.set_shader_parameter("far_ring", true)
	var city := ShaderMaterial.new()
	city.shader = preload("res://shaders/city.gdshader")
	city.set_shader_parameter("ortho", ortho)
	var context := city.duplicate() as ShaderMaterial    # the generated GLB's plain context blocks
	context.set_shader_parameter("world_uv", true)
	city_mats = [city, context]
	var water := ShaderMaterial.new()
	water.shader = preload("res://shaders/water.gdshader")
	water.set_shader_parameter("normal_a", _wave_texture(11, 0.012, 1.4))
	water.set_shader_parameter("normal_b", _wave_texture(29, 0.02, 1.0))
	for mi in bd.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.name == "Terrain_Far":
			m.material_override = far
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif m.name.begins_with("Terrain"):
			m.material_override = terrain
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif m.name.begins_with("City"):
			m.material_override = city
			m.visibility_range_end = 5000.0
		elif m.name.begins_with("Water"):
			m.material_override = water
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var ctx := get_node_or_null("City/Site_Context") as MeshInstance3D
	if ctx:
		ctx.material_override = context


func _setup_lamps() -> void:
	## night lighting: a warm light at every street lamp of the generated city, glowing lamp glass
	var holder := get_node_or_null("City/Props_Lamps_LOD0")
	if holder == null:
		return
	var pts: Array[Vector3] = []
	for mmi in holder.get_children():
		if not mmi is MultiMeshInstance3D:
			continue
		var mm: MultiMesh = mmi.multimesh
		var ab := mm.mesh.get_aabb()
		var head := Vector3(ab.get_center().x, ab.end.y - 0.22 * ab.size.y, ab.get_center().z)
		for i in mm.instance_count:
			pts.append((mmi as Node3D).global_transform * mm.get_instance_transform(i) * head)
	# lamp glass materials (Lamp_Glass on the lanterns, street_lamp_02_glass) glow at night
	for gi in get_node("City").find_children("*", "GeometryInstance3D", true, false):
		var mesh: Mesh = null
		if gi is MeshInstance3D:
			mesh = gi.mesh
		elif gi is MultiMeshInstance3D and gi.multimesh:
			mesh = gi.multimesh.mesh
		if mesh == null:
			continue
		for si in mesh.get_surface_count():
			var mat := mesh.surface_get_material(si) as StandardMaterial3D
			if mat and "lamp" in mat.resource_name.to_lower() and "glass" in mat.resource_name.to_lower() and not lamp_glass.has(mat):
				mat.emission_enabled = true
				mat.emission = Color(1.0, 0.75, 0.42)
				lamp_glass.append(mat)
	for i in pts.size():
		var l := OmniLight3D.new()
		l.position = pts[i]
		l.light_color = Color(1.0, 0.72, 0.42)
		l.omni_range = 15.0
		l.omni_attenuation = 1.1
		l.shadow_enabled = false
		l.distance_fade_enabled = true
		l.distance_fade_begin = 180.0
		l.distance_fade_length = 40.0
		l.visible = false
		add_child(l)
		lamp_lights.append(l)


func _wave_texture(seed: int, freq: float, strength: float) -> NoiseTexture2D:
	var n := FastNoiseLite.new()
	n.seed = seed
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = freq
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = 4
	var t := NoiseTexture2D.new()
	t.width = 512
	t.height = 512
	t.seamless = true
	t.as_normal_map = true
	t.bump_strength = strength * 6.0
	t.noise = n
	return t


# ------------------------------------------------------------------ sun & moon
static func solar_direction(clock: float, doy: int, lat: float, lon: float, utc_offset: float) -> Vector3:
	## direction towards the sun (x = east, y = up, z = south)
	var solar := clock - utc_offset + lon / 15.0                    # mean solar time (good enough here)
	var decl := deg_to_rad(23.44) * sin(TAU * (284.0 + doy) / 365.0)
	var ha := deg_to_rad(15.0 * (solar - 12.0))
	var phi := deg_to_rad(lat)
	var sin_el := sin(phi) * sin(decl) + cos(phi) * cos(decl) * cos(ha)
	var el := asin(sin_el)
	var az := atan2(sin(ha), cos(ha) * sin(phi) - tan(decl) * cos(phi)) + PI   # from north, clockwise
	return Vector3(cos(el) * sin(az), sin(el), -cos(el) * cos(az))


func _update_sun() -> void:
	if sun == null:
		return
	sun_vec = solar_direction(clock_time, day_of_year, LATITUDE, LONGITUDE, UTC_OFFSET)
	var moon_vec := Vector3(-sun_vec.x * 0.9 + 0.2, max(-sun_vec.y, 0.05) * 0.8 + 0.25, -sun_vec.z * 0.9).normalized()
	var h := sun_vec.y
	_aim(sun, sun_vec)
	_aim(moon, moon_vec)
	var day := smoothstep(-0.06, 0.12, h)
	sun.visible = h > -0.06
	sun.light_energy = 2.6 * day * lerp(0.55, 1.0, smoothstep(0.0, 0.5, h))
	sun.light_color = Color(1.0, 0.50, 0.24).lerp(Color(1.0, 0.95, 0.88), smoothstep(0.0, 0.45, h))
	var night := 1.0 - smoothstep(-0.16, -0.02, h)
	moon.visible = night > 0.01
	moon.light_energy = 0.14 * night
	var dark := 1.0 - smoothstep(-0.10, 0.04, h)          # street lights / lit windows
	for m in city_mats:
		m.set_shader_parameter("night", dark)
	for l in lamp_lights:
		l.visible = dark > 0.01
		l.light_energy = 5.0 * dark
	for m in lamp_glass:
		m.emission_energy_multiplier = lerp(0.6, 14.0, dark)
	if sky_mat:
		sky_mat.set_shader_parameter("sun_dir", sun_vec)
		sky_mat.set_shader_parameter("moon_dir", moon_vec)
	if env:
		# brighter exposure at dusk and at night, warmer fog at sunset
		env.tonemap_exposure = lerp(2.2, 0.95, smoothstep(-0.15, 0.2, h))
		var golden := (1.0 - smoothstep(0.02, 0.45, h)) * smoothstep(-0.16, -0.01, h)
		var fog_day := Color(0.66, 0.75, 0.86).lerp(Color(0.95, 0.62, 0.42), golden * 0.8)
		env.fog_light_color = Color(0.03, 0.04, 0.07).lerp(fog_day, smoothstep(-0.14, 0.15, h))
		env.volumetric_fog_albedo = Color(0.9, 0.9, 0.95).lerp(Color(1.0, 0.8, 0.65), golden)


func _aim(light: DirectionalLight3D, towards: Vector3) -> void:
	var up := Vector3.UP if absf(towards.y) < 0.999 else Vector3.FORWARD
	light.global_transform = Transform3D(Basis.looking_at(-towards, up), Vector3.ZERO)


func time_string() -> String:
	var hh := int(clock_time)
	var mm := int((clock_time - hh) * 60.0)
	return "%02d:%02d" % [hh, mm]


# ------------------------------------------------------------------ quality presets
func set_quality(q: int) -> void:
	quality = clampi(q, 0, 2)
	env.ssao_enabled = quality >= 1
	env.ssil_enabled = quality >= 1
	env.ssr_enabled = quality >= 1
	env.volumetric_fog_enabled = quality >= 1
	env.sdfgi_enabled = quality >= 2
	if quality >= 2:
		env.sdfgi_use_occlusion = true
		env.sdfgi_cascades = 6
		env.sdfgi_min_cell_size = 0.25
		env.sdfgi_energy = 0.9
	if quality >= 2:
		env.ssao_radius = 1.4
		env.ssil_radius = 6.0
		env.ssr_max_steps = 192
		env.volumetric_fog_detail_spread = 1.5
	sun.directional_shadow_max_distance = [300.0, 700.0, 1100.0][quality]
	# Ultra: tighter first cascades (16k map) -> crisp shadows of railings, blinds and balconies up close
	sun.directional_shadow_split_1 = [0.04, 0.04, 0.025][quality]
	sun.directional_shadow_split_2 = [0.12, 0.12, 0.08][quality]
	sun.directional_shadow_split_3 = [0.35, 0.35, 0.3][quality]
	sun.light_angular_distance = [0.0, 0.6, 0.6][quality]
	sun.shadow_blur = [1.0, 1.0, 1.4][quality]
	moon.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if quality < 2 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	# street lamps cast shadows on Ultra (faded out beyond 60 m)
	for l in lamp_lights:
		l.shadow_enabled = quality >= 2
		l.distance_fade_shadow = 60.0
	# High/Ultra: FSR2 at native resolution as temporal anti-aliasing. It keeps thin geometry (grates,
	# railings, leaves), fine texture detail and the SSAO/SSIL/SSR noise stable while the camera moves;
	# without it they shimmer and crawl. Fast: FXAA only.
	var vp := get_viewport()
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR if quality == 0 else Viewport.SCALING_3D_MODE_FSR2
	vp.scaling_3d_scale = 1.0
	vp.fsr_sharpness = 0.3
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if quality == 0 else Viewport.SCREEN_SPACE_AA_DISABLED


func quality_name() -> String:
	return ["Fast", "High", "Ultra"][quality]


# ------------------------------------------------------------------ flicker test (-- --flicker=<dir>)
func _flicker_test(dir: String) -> void:
	## two frames per bookmark, the second with the camera moved 1 cm sideways: stable surfaces barely
	## change, z-fighting and noisy screen-space effects do (compare the pairs)
	DirAccess.make_dir_recursive_absolute(dir)
	var cam: Camera3D = get_node("Camera")
	for b in [0, 1, 2]:
		for s in 2:
			var p: Vector3 = BOOKMARKS[b][1]
			var t: Vector3 = BOOKMARKS[b][2]
			var right := (t - p).cross(Vector3.UP).normalized()
			cam.jump_to(p + right * 0.01 * s, t + right * 0.01 * s)
			for f in 60:
				await get_tree().process_frame
			get_viewport().get_texture().get_image().save_png("%s/b%d_%d.png" % [dir, b, s])
	get_tree().quit()


# ------------------------------------------------------------------ single shots (-- --shot=x,y,z,tx,ty,tz,hour,file.png ...)
func _shots(list: Array[String]) -> void:
	var cam: Camera3D = get_node("Camera")
	for s in list:
		var v := s.split(",")
		cam.jump_to(Vector3(v[0].to_float(), v[1].to_float(), v[2].to_float()),
			Vector3(v[3].to_float(), v[4].to_float(), v[5].to_float()))
		clock_time = v[6].to_float()
		for f in 90:
			await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png(v[7])
		print("shot: ", v[7])
	get_tree().quit()


# ------------------------------------------------------------------ fly-through capture (-- --fly=<dir>)
const FLIGHTS := [
	# from, to, look-at (null = look along the path), metres per frame. Each one crosses the building LOD
	# thresholds (70 m, 260 m) for many buildings while the camera keeps moving.
	[Vector3(320.0, 60.0, 190.0), Vector3(-30.0, 12.0, 70.0), Vector3(-80.0, 8.0, 60.0), 0.35],
	[Vector3(-59.0, 1.75, 51.1), Vector3(30.0, 1.75, 107.0), null, 0.12],
	[Vector3(-120.0, 30.0, -160.0), Vector3(150.0, 30.0, 120.0), null, 0.45],
]


func _fly(dir: String) -> void:
	## moves the camera with a constant velocity along each flight and saves every 3rd frame (half size):
	## LOD switches, pop-in, transparency or flicker show up as differences between neighbouring frames
	DirAccess.make_dir_recursive_absolute(dir)
	var cam: Camera3D = get_node("Camera")
	cam.set_process(false)
	for fi in FLIGHTS.size():
		var fl: Array = FLIGHTS[fi]
		var a: Vector3 = fl[0]
		var b: Vector3 = fl[1]
		var n := int(a.distance_to(b) / float(fl[3]))
		var look = fl[2]
		for i in n + 1:
			var p := a.lerp(b, float(i) / n)
			var tgt: Vector3 = look if look != null else p + (b - a).normalized() * 10.0
			cam.global_position = p
			cam.look_at(tgt, Vector3.UP)
			if i == 0:
				for w in 60:
					await get_tree().process_frame
			await get_tree().process_frame
			if i % 3 == 0:
				var img := get_viewport().get_texture().get_image()
				img.resize(img.get_width() / 2, img.get_height() / 2, Image.INTERPOLATE_BILINEAR)
				img.save_jpg("%s/f%d_%04d.jpg" % [dir, fi, i], 0.85)
		print("fly: flight %d, %d frames, %d fps" % [fi, n, Engine.get_frames_per_second()])
	get_tree().quit()


# ------------------------------------------------------------------ screenshot tour (-- --tour=<dir>)
func _tour(dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir)
	var cam: Camera3D = get_node("Camera")
	var shots := [
		[0, 19.0], [1, 19.0], [2, 19.0], [3, 19.0], [4, 19.0], [5, 21.3], [2, 12.5], [0, 22.6], [3, 22.6],
	]
	for i in shots.size():
		var s: Array = shots[i]
		clock_time = s[1]
		cam.jump_to(BOOKMARKS[s[0]][1], BOOKMARKS[s[0]][2])
		for f in 90:
			await get_tree().process_frame
		var img := get_viewport().get_texture().get_image()
		var path := "%s/shot_%d_%s.png" % [dir, i, (BOOKMARKS[s[0]][0] as String).to_snake_case().replace("é", "e").replace("ú", "u")]
		img.save_png(path)
		print("tour: saved %s  (%d fps, %d draw calls, %.1f M primitives)" % [path, Engine.get_frames_per_second(),
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1.0e6])
	get_tree().quit()
