// Backdrop buildings (extruded Catastro footprints around the generated block) and the generated
// GLB's plain "Site_Context" blocks.
//  roofs : the orthophoto sampled by world position (real roof colours, terraces, courtyards)
//  walls : plaster tint + procedural windows with blinds, shopfronts on the ground floor; the pattern
//          (frames, sills, shutters, railings, floor bands, cornice line, rain streaks, awnings) fades to its
//          average colour when one bay is only a few pixels wide. UV.y < 0 = plain wall (parapets). At night a share of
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
uniform float wall_brightness = 0.60;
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

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

// 1 inside the box centred at c with half size h
float rect(vec2 p, vec2 c, vec2 h) {
	vec2 d = step(abs(p - c), h);
	return d.x * d.y;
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
		// weathering: blotches metres wide, streaks that run down
		float blotch = vnoise(vec2(u, v) * 0.35 + seed * 50.0) * 0.6 + vnoise(vec2(u, v) * 1.7) * 0.4;
		float streak = vnoise(vec2(u * 3.1 + seed * 9.0, v * 0.18));
		wall *= 0.84 + 0.22 * blotch - 0.10 * smoothstep(0.55, 0.95, streak);
		float f = (v - base_sink) / floor_h;
		float fi = floor(f);
		float fy = fract(f);
		float sp = 2.7 + seed * 1.1;
		float ci = floor(u / sp);
		float cx = fract(u / sp);
		vec2 m = vec2((cx - 0.5) * sp, fy * floor_h);        // metres from the bay centre / floor
		float r1 = h21(vec2(ci, fi) + seed * 17.0);
		float col_r = h21(vec2(ci, seed * 23.0));
		bool old = fract(seed * 5.3) > 0.45;

		float win = 0.0;
		float shut = 0.0;
		float lit_p = 0.0;
		vec3 frame_c = old ? mix(vec3(0.16, 0.09, 0.05), vec3(0.06, 0.16, 0.10), step(0.5, fract(seed * 11.0))) : vec3(0.72, 0.72, 0.70);
		vec3 trim = mix(vec3(0.80, 0.77, 0.70), wall * 1.25, 0.35);
		vec3 base = wall;
		vec3 glass = vec3(0.035, 0.045, 0.055) + 0.05 * step(0.6, fract(r1 * 7.0)) * vec3(1.0, 0.9, 0.75);
		vec3 shutter = mix(vec3(0.38, 0.27, 0.16), vec3(0.70, 0.68, 0.62), step(0.45, fract(seed * 7.0)));
		shutter = mix(shutter, vec3(0.10, 0.24, 0.14), step(0.80, fract(seed * 3.7)));
		if (v >= 0.0 && fi >= 1.0) {
			bool balc = col_r < 0.45;
			float hw = old ? 0.55 : 0.75;
			vec2 c = balc ? vec2(0.0, 1.17) : vec2(0.0, 1.68);
			vec2 h = vec2(hw, balc ? 1.13 : 0.70);
			// surround, sill, floor band
			base = mix(base, trim, (old ? 1.0 : 0.0) * rect(m, c, h + 0.15));
			base = mix(base, trim * 0.9, rect(m, vec2(0.0, c.y - h.y - 0.04), vec2(hw + 0.12, 0.05)));
			base = mix(base, trim, (old ? 1.0 : 0.0) * step(m.y, 0.14));
			base *= 1.0 - 0.35 * step(m.y, 0.0 + 0.02) * (old ? 1.0 : 0.0);
			win = rect(m, c, h);
			shut = win * step(c.y + h.y - r1 * r1 * 2.0 * h.y, m.y);
			float bars = max(1.0 - step(0.035, abs(m.x)), 1.0 - step(0.06, hw - abs(m.x)));
			bars = max(bars, 1.0 - step(0.06, h.y - abs(m.y - c.y)));
			base = mix(base, glass, win);
			base = mix(base, frame_c, win * bars);
			base = mix(base, shutter * (0.85 + 0.15 * step(0.5, fract(m.y * 14.0))), shut);
			// shadow of the lintel in the reveal
			base *= 1.0 - 0.45 * win * smoothstep(0.32, 0.0, c.y + h.y - m.y);
			// open louvred shutters beside the window
			float leaf = (old && !balc && fract(seed * 19.0) > 0.5) ? rect(vec2(abs(m.x), m.y), vec2(hw + 0.36, c.y), vec2(0.26, h.y)) : 0.0;
			base = mix(base, frame_c * (0.75 + 0.35 * step(0.5, fract(m.y * 11.0))), leaf);
			if (balc) {                                       // slab, its shadow, railing
				base *= 1.0 - 0.4 * rect(m, vec2(0.0, -0.30 + floor_h * step(floor_h * 0.5, m.y)), vec2(hw + 0.42, 0.30));
				float rail = rect(m, vec2(0.0, 0.52), vec2(hw + 0.42, 0.50)) * max(step(0.72, fract(m.x * 8.0)), step(0.45, abs(m.y - 0.52)));
				base = mix(base, vec3(0.03), rail * 0.9);
				base = mix(base, trim, rect(m, vec2(0.0, 0.04), vec2(hw + 0.45, 0.06)));
			}
			lit_p = 0.42;
		} else if (v >= 0.0 && fi >= 0.0) {
			float shop_r = h21(vec2(ci, seed * 31.0));
			base = mix(base, trim * 0.55, step(m.y, 0.75));       // dado
			if (shop_r > 0.4) {
				vec3 sign_c = 0.5 * vec3(h21(vec2(ci, 3.0 + seed)), h21(vec2(ci, 7.0 + seed)), h21(vec2(ci, 11.0 + seed)));
				win = rect(m, vec2(0.0, 1.25), vec2(sp * 0.38, 1.15));
				base = mix(base, sign_c, rect(m, vec2(0.0, 2.68), vec2(sp * 0.42, 0.22)));
				shut = win * step(0.78, h21(vec2(ci, seed * 7.0))) * step(0.1, m.y);
				base = mix(base, glass + sign_c * 0.12, win);
				base = mix(base, vec3(0.06), win * max(1.0 - step(0.05, abs(m.x - 0.35)), 1.0 - step(0.35, m.y)));
				base = mix(base, vec3(0.30, 0.31, 0.32) * (0.8 + 0.3 * fract(m.y * 9.0)), shut);
				float aw = step(0.62, fract(shop_r * 9.0)) * rect(m, vec2(0.0, 2.25), vec2(sp * 0.42, 0.26));
				base = mix(base, mix(vec3(0.70, 0.67, 0.60), sign_c + 0.12, step(0.5, fract(m.x * 2.5))), aw);
				lit_p = 0.55;
			} else {
				win = rect(m, vec2(0.0, 1.12), vec2(0.62, 1.12));
				base = mix(base, trim, rect(m, vec2(0.0, 1.2), vec2(0.80, 1.22)));
				base = mix(base, vec3(0.13, 0.065, 0.035) * (0.8 + 0.4 * step(0.08, abs(fract(m.x * 1.7) - 0.5))), win);
				shut = win;
			}
		}
		vec3 near_col = base;
		float near_r = mix(0.9, mix(0.12, 0.65, shut), win);

		// anti-aliasing: blend to the average facade colour when one bay is only a few pixels wide
		float fw = max(fwidth(u / sp), fwidth(f));
		float k = 1.0 - smoothstep(0.12, 0.4, fw);
		vec3 far_col = mix(wall, glass, 0.20) * 0.95;
		ALBEDO = mix(far_col, near_col, k);
		ROUGHNESS = mix(0.82, near_r, k);
		SPECULAR = 0.5;
		float ao = v < 0.0 ? 0.9 : mix(0.62, 1.0, smoothstep(0.0, 1.6, v));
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
