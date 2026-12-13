// Backdrop buildings (extruded Catastro footprints around the generated block) and the generated
// GLB's plain "Site_Context" blocks.
//  roofs : the orthophoto sampled by world position (real roof colours, terraces, courtyards)
//  walls : plaster tint + procedural windows with blinds, shopfronts on the ground floor; the pattern
//          fades to its average colour when one bay is only a few pixels wide. At night a share of
//          the windows lights up.
// Backdrop mesh data (scripts/make_backdrop.py): UV = (metres along the wall, metres above the base),
// COLOR = (wall tint rgb, per-building random a). With world_uv the same is derived from the world
// position instead (for meshes without that data).
shader_type spatial;
render_mode cull_back;

uniform sampler2D ortho : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float half_extent = 4000.0;
uniform float floor_h = 3.05;
uniform float base_sink = 0.4;
uniform float wall_brightness = 0.82;
uniform bool world_uv = false;
uniform float world_base = -1.0;          // world_uv: height where floor 0 starts
uniform vec3 context_tint : source_color = vec3(0.93, 0.88, 0.78);
uniform float night = 0.0;

varying vec3 wpos;
varying vec3 wnrm;

float h21(vec2 p) {
	p = fract(p * vec2(233.34, 851.73));
	p += dot(p, p + 23.45);
	return fract(p.x * p.y);
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	float seed = COLOR.a;
	vec3 tint = COLOR.rgb;
	float u = UV.x;
	float v = UV.y;
	if (world_uv) {
		vec2 cell = floor(wpos.xz / 9.0);
		seed = h21(cell + 0.37);
		vec3 alt = mix(vec3(0.95, 0.93, 0.88), vec3(0.90, 0.78, 0.58), step(0.6, h21(cell + 5.1)));
		tint = mix(context_tint, alt, step(0.5, seed));
		vec2 t = normalize(vec2(-wnrm.z, wnrm.x) + 1e-5);
		u = dot(wpos.xz, t);
		v = wpos.y - world_base + base_sink;
	}
	if (wnrm.y > 0.5) {
		vec2 uv = (wpos.xz + half_extent) / (2.0 * half_extent);
		ALBEDO = texture(ortho, uv).rgb * 1.05;
		ROUGHNESS = 0.85;
		SPECULAR = 0.3;
	} else {
		vec3 wall = tint * wall_brightness;
		float f = (v - base_sink) / floor_h;
		float fi = floor(f);
		float fy = fract(f);
		float sp = 3.0 + seed * 1.3;
		float ci = floor(u / sp);
		float cx = fract(u / sp);

		float win = 0.0;
		float shut = 0.0;
		float bal = 0.0;
		float lit_p = 0.0;
		if (fi >= 1.0) {
			float ww = 0.19 + 0.07 * fract(seed * 13.0);
			win = step(abs(cx - 0.5), ww) * step(0.26, fy) * step(fy, 0.84);
			float r = h21(vec2(ci, fi) + seed * 17.0);
			float blind = r * r;
			shut = win * step(0.84 - blind * 0.56, fy);
			bal = step(0.6, fract(seed * 5.3)) * step(abs(cx - 0.5), ww + 0.08) * step(0.22, fy) * step(fy, 0.26);
			lit_p = 0.42;
		} else if (fi >= 0.0) {
			float r = h21(vec2(ci, seed * 31.0));
			if (r > 0.45) {
				win = step(abs(cx - 0.5), 0.37) * step(0.06, fy) * step(fy, 0.80);
				lit_p = 0.55;
			} else {
				win = step(abs(cx - 0.5), 0.14) * step(0.0, fy) * step(fy, 0.74);
			}
			shut = win * step(0.75, h21(vec2(ci, seed * 7.0))) * step(0.3, fy);   // closed shop shutters
		}
		vec3 glass = vec3(0.035, 0.045, 0.055);
		vec3 shutter = mix(vec3(0.38, 0.27, 0.16), vec3(0.80, 0.78, 0.72), step(0.45, fract(seed * 7.0)));
		shutter = mix(shutter, vec3(0.20, 0.33, 0.22), step(0.85, fract(seed * 3.7)));
		vec3 near_col = mix(wall, mix(glass, shutter, shut), win);
		near_col = mix(near_col, wall * 0.55, bal);
		float near_r = mix(0.9, mix(0.3, 0.65, shut), win);

		// anti-aliasing: blend to the average facade colour when one bay is only a few pixels wide
		float fw = max(fwidth(u / sp), fwidth(f));
		float k = 1.0 - smoothstep(0.12, 0.4, fw);
		vec3 far_col = mix(wall, glass, 0.16) * 0.97;
		ALBEDO = mix(far_col, near_col, k);
		ROUGHNESS = mix(0.82, near_r, k);
		SPECULAR = 0.5;
		float ao = mix(0.62, 1.0, smoothstep(0.0, 1.6, v)) * mix(0.9, 1.0, step(base_sink + floor_h, v));
		ALBEDO *= ao;

		if (night > 0.0) {
			float on = step(1.0 - lit_p, h21(vec2(ci * 1.7 + fi * 3.1, seed * 13.0 + 2.0)));
			vec3 warm = mix(vec3(1.0, 0.70, 0.40), vec3(1.0, 0.92, 0.80), step(0.8, h21(vec2(ci, fi + 9.0))));
			vec3 e_near = warm * 1.3 * win * (1.0 - shut * 0.85) * on;
			vec3 e_far = vec3(1.0, 0.75, 0.48) * 0.09 * step(0.0, fi);
			EMISSION = mix(e_far, e_near, k) * night;
		}
	}
}
