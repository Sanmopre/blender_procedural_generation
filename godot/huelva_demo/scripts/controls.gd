extends Node
## Non-camera keys (no on-screen UI: the window shows only the scene).
##   ← / →  change the hour (Shift: faster)    P  let time run    C  cloud cover
##   F2  quality (Fast / High / Ultra)          F12  screenshot to user://screenshots
##   F11  fullscreen                            Esc  release the mouse (in free_camera.gd)

var main: Node3D


func _ready() -> void:
	main = get_parent()


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed) or (event as InputEventKey).echo:
		return
	match (event as InputEventKey).keycode:
		KEY_P:
			main.time_flow = 0.0 if main.time_flow != 0.0 else 0.5
		KEY_C:
			var levels := [0.0, 0.25, 0.42, 0.6, 0.8]
			var i := 0
			for j in levels.size():
				if absf(levels[j] - main.cloud_coverage) < 0.01:
					i = j
			main.cloud_coverage = levels[(i + 1) % levels.size()]
		KEY_F2:
			main.set_quality((main.quality + 1) % 3)
		KEY_F11:
			var w := get_window()
			w.mode = Window.MODE_WINDOWED if w.mode == Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN
		KEY_F12:
			DirAccess.make_dir_recursive_absolute("user://screenshots")
			var p := "user://screenshots/huelva_%s.png" % Time.get_datetime_string_from_system().replace(":", "-")
			get_viewport().get_texture().get_image().save_png(p)
			print("screenshot: ", ProjectSettings.globalize_path(p))


func _process(delta: float) -> void:
	var step := 0.0
	if Input.is_key_pressed(KEY_RIGHT): step += 1.0
	if Input.is_key_pressed(KEY_LEFT): step -= 1.0
	if step != 0.0:
		main.clock_time += step * delta * (3.0 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
