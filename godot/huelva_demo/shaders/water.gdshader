// Estuary water: three scrolling normal layers at different scales, very smooth so the sky,
// the sun and (with SSR) the shore reflect in it. Calmer with distance to avoid shimmering.
shader_type spatial;
render_mode cull_back;

uniform sampler2D normal_a : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_b : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 water_color : source_color = vec3(0.05, 0.085, 0.085);
uniform float wave_speed = 1.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	float t = TIME * wave_speed;
	vec3 a = texture(normal_a, p * 0.031 + t * vec2(0.011, 0.007)).xyz;
	vec3 b = texture(normal_b, p * 0.073 - t * vec2(0.009, 0.013)).xyz;
	vec3 c = texture(normal_a, p * 0.0045 + t * vec2(0.0018, -0.0011)).xyz;
	NORMAL_MAP = normalize((a + b) * 0.5 * 0.7 + c * 0.3);
	float dist = length(wpos - CAMERA_POSITION_WORLD);
	NORMAL_MAP_DEPTH = mix(0.9, 0.2, smoothstep(40.0, 2500.0, dist));
	ALBEDO = water_color;
	METALLIC = 0.0;
	ROUGHNESS = mix(0.03, 0.08, smoothstep(100.0, 3000.0, dist));
	SPECULAR = 0.55;
}
