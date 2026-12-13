// Backdrop terrain: the PNOA orthophoto draped on the DEM, with a light grade so the photo's baked
// shading sits under the real sun. The far ring (edge of the data -> horizon) uses a heavily blurred
// sample that fades into a plain land colour, so the stretched edge pixels never show.
shader_type spatial;
render_mode cull_back;

uniform sampler2D ortho : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float saturation = 0.9;
uniform float brightness = 0.95;
uniform vec3 tint = vec3(1.0, 0.98, 0.95);
uniform bool far_ring = false;
uniform vec3 far_color : source_color = vec3(0.47, 0.44, 0.36);

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 c;
	if (far_ring) {
		c = textureLod(ortho, UV, 10.0).rgb;
		c = mix(c, far_color, smoothstep(4000.0, 7000.0, max(abs(wpos.x), abs(wpos.z))));
	} else {
		c = texture(ortho, UV).rgb;
	}
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(vec3(l), c, saturation) * brightness * tint;
	ALBEDO = c;
	ROUGHNESS = 0.95;
	SPECULAR = 0.25;
}
