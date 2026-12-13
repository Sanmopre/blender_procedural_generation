extends Camera3D
## Free-fly camera.
##   Right mouse (hold) or Tab (toggle): look around      W A S D: move      Q / E: down / up
##   Shift: x4 faster      Alt: x0.25 slower      Mouse wheel: change base speed
##   1-6: fly to a bookmark (see main.gd BOOKMARKS)

@export var speed := 10.0
@export var look_sensitivity := 0.0022
@export var smoothing := 10.0

var yaw := 0.0
var pitch := 0.0
var velocity := Vector3.ZERO
var captured := false
var held := false
var _tween: Tween


func _ready() -> void:
	near = 0.05
	far = 60000.0
	fov = 68.0
	var e := global_transform.basis.get_euler()
	pitch = e.x
	yaw = e.y


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT:
			held = mb.pressed
			_update_mouse()
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			speed = clampf(speed * 1.2, 0.5, 1500.0)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			speed = clampf(speed / 1.2, 0.5, 1500.0)
	elif event is InputEventMouseMotion and (captured or held):
		var mm := event as InputEventMouseMotion
		_stop_tween()
		yaw -= mm.relative.x * look_sensitivity
		pitch = clampf(pitch - mm.relative.y * look_sensitivity, -1.55, 1.55)
	elif event is InputEventKey and event.pressed and not event.echo:
		var k := event as InputEventKey
		if k.keycode == KEY_TAB:
			captured = not captured
			_update_mouse()
		elif k.keycode == KEY_ESCAPE:
			captured = false
			_update_mouse()
		elif k.keycode >= KEY_1 and k.keycode <= KEY_9:
			var main := get_parent()
			var i := int(k.keycode - KEY_1)
			if "BOOKMARKS" in main and i < main.BOOKMARKS.size():
				fly_to(main.BOOKMARKS[i][1], main.BOOKMARKS[i][2])


func _update_mouse() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if (captured or held) else Input.MOUSE_MODE_VISIBLE


func _process(delta: float) -> void:
	if _tween == null or not _tween.is_running():
		var dir := Vector3.ZERO
		if Input.is_physical_key_pressed(KEY_W): dir.z -= 1.0
		if Input.is_physical_key_pressed(KEY_S): dir.z += 1.0
		if Input.is_physical_key_pressed(KEY_A): dir.x -= 1.0
		if Input.is_physical_key_pressed(KEY_D): dir.x += 1.0
		if Input.is_physical_key_pressed(KEY_E) or Input.is_physical_key_pressed(KEY_SPACE): dir.y += 1.0
		if Input.is_physical_key_pressed(KEY_Q) or Input.is_physical_key_pressed(KEY_CTRL): dir.y -= 1.0
		var mult := 1.0
		if Input.is_key_pressed(KEY_SHIFT): mult = 4.0
		if Input.is_key_pressed(KEY_ALT): mult = 0.25
		var b := Basis.from_euler(Vector3(pitch, yaw, 0.0))
		var target := (b * Vector3(dir.x, 0.0, dir.z) + Vector3(0.0, dir.y, 0.0)).limit_length(1.0) * speed * mult
		velocity = velocity.lerp(target, 1.0 - exp(-smoothing * delta))
		global_position += velocity * delta
		global_transform.basis = b


func _stop_tween() -> void:
	if _tween and _tween.is_running():
		_tween.kill()
		var e := global_transform.basis.get_euler()
		pitch = e.x
		yaw = e.y


func _angles_towards(from: Vector3, to: Vector3) -> Vector2:
	var d := (to - from).normalized()
	return Vector2(asin(clampf(d.y, -1.0, 1.0)), atan2(-d.x, -d.z))


func jump_to(pos: Vector3, look_at_pos: Vector3) -> void:
	_stop_tween()
	var a := _angles_towards(pos, look_at_pos)
	pitch = a.x
	yaw = a.y
	velocity = Vector3.ZERO
	global_transform = Transform3D(Basis.from_euler(Vector3(pitch, yaw, 0.0)), pos)


func fly_to(pos: Vector3, look_at_pos: Vector3) -> void:
	_stop_tween()
	velocity = Vector3.ZERO
	var a := _angles_towards(pos, look_at_pos)
	var q0 := global_transform.basis.get_rotation_quaternion()
	var q1 := Basis.from_euler(Vector3(a.x, a.y, 0.0)).get_rotation_quaternion()
	var p0 := global_position
	var dist := p0.distance_to(pos)
	var lift := clampf(dist * 0.25, 0.0, 400.0)
	var dur := clampf(1.2 + dist / 900.0, 1.2, 4.0)
	_tween = create_tween()
	_tween.tween_method(func(t: float) -> void:
		var s := t * t * (3.0 - 2.0 * t)
		var p := p0.lerp(pos, s) + Vector3.UP * lift * sin(PI * s)
		global_transform = Transform3D(Basis(q0.slerp(q1, s)), p)
	, 0.0, 1.0, dur)
	_tween.finished.connect(func() -> void:
		pitch = a.x
		yaw = a.y)
