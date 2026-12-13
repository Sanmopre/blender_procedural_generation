// Sky: day/sunset/night gradient, sun glow + disk, moon, stars and two layers of drifting clouds.
// Driven by uniforms from scripts/main.gd (sun_dir, moon_dir, cloud_offset), not by the light, so the
// moon light at night does not turn the sky blue.
shader_type sky;
render_mode use_debanding;

uniform vec3 sun_dir = vec3(0.3, 0.5, -0.8);
uniform vec3 moon_dir = vec3(-0.3, 0.4, 0.8);
uniform vec2 cloud_offset = vec2(0.0);
uniform float cloud_coverage : hint_range(0.0, 1.0) = 0.42;
uniform float exposure = 1.0;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
			mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float fbm(vec2 p, int oct) {
	float v = 0.0;
	float a = 0.5;
	mat2 r = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < oct; i++) {
		v += a * noise(p);
		p = r * p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 d = normalize(EYEDIR);
	vec3 sd = normalize(sun_dir);
	float sun_h = sd.y;
	float day = smoothstep(-0.14, 0.22, sun_h);
	float golden = (1.0 - smoothstep(0.02, 0.45, sun_h)) * smoothstep(-0.16, -0.01, sun_h);
	float cs = dot(d, sd);
	float y = max(d.y, 0.0);

	// --- base gradient
	vec3 zen = mix(vec3(0.004, 0.007, 0.020), vec3(0.13, 0.30, 0.70), day);
	vec3 hor = mix(vec3(0.020, 0.028, 0.050), vec3(0.60, 0.73, 0.88), day);
	vec3 warm = vec3(1.0, 0.42, 0.15);
	float toward = pow(clamp(cs * 0.5 + 0.5, 0.0, 1.0), 2.5);
	hor = mix(hor, warm * mix(0.35, 1.0, toward), golden * (0.30 + 0.70 * toward));
	zen = mix(zen, vec3(0.16, 0.20, 0.42), golden * 0.35);
	vec3 col = mix(hor, zen, pow(y, 0.42));
	// thin bright band right at the horizon
	col += hor * 0.25 * exp(-abs(d.y) * 28.0) * day;
	// below the horizon: haze (terrain and water cover most of it)
	if (d.y < 0.0) {
		col = mix(hor * 0.9, hor * 0.45, smoothstep(0.0, -0.4, d.y));
	}

	// --- sun glow (mie) and disk
	vec3 sun_col = mix(vec3(1.0, 0.50, 0.22), vec3(1.0, 0.95, 0.88), smoothstep(0.0, 0.45, sun_h));
	float above = smoothstep(-0.06, 0.02, sun_h);
	col += sun_col * (pow(max(cs, 0.0), 10.0) * 0.28 + pow(max(cs, 0.0), 180.0) * 0.9) * mix(1.0, 1.8, golden) * above;
	float disk = smoothstep(0.99986, 0.99992, cs) * smoothstep(-0.02, 0.0, d.y);
	col += sun_col * disk * 40.0 * above;

	// --- night: stars and moon
	float night = 1.0 - day;
	if (night > 0.0 && d.y > 0.0) {
		vec2 sp = d.xz / (d.y + 0.6) * 220.0;
		float st = hash(floor(sp));
		float tw = smoothstep(0.9965, 1.0, st) * smoothstep(0.35, 0.0, length(fract(sp) - 0.5));
		col += vec3(0.85, 0.9, 1.0) * tw * 2.0 * night * smoothstep(0.0, 0.25, d.y);
		vec3 md = normalize(moon_dir);
		float mc = dot(d, md);
		col += vec3(0.75, 0.8, 0.95) * smoothstep(0.99990, 0.99994, mc) * 6.0 * night;
		col += vec3(0.25, 0.3, 0.45) * pow(max(mc, 0.0), 60.0) * 0.25 * night;
	}

	// --- clouds: a fluffy cumulus layer and a thin high cirrus layer
	if (d.y > 0.0) {
		float fade = smoothstep(0.0, 0.18, d.y);
		vec2 p = d.xz / (d.y + 0.06);
		vec3 cl_dark = mix(vec3(0.03, 0.035, 0.05), vec3(0.52, 0.56, 0.64), day);
		cl_dark = mix(cl_dark, vec3(0.45, 0.30, 0.30), golden * 0.6);
		vec3 cl_lit = mix(vec3(0.10, 0.11, 0.14), sun_col * 1.05, day);
		cl_lit = mix(cl_lit, vec3(1.0, 0.60, 0.35), golden * 0.7);

		// cirrus
		vec2 pc = p * vec2(0.35, 1.2) * 0.6 + cloud_offset * 0.4;
		float ci = fbm(pc, 4);
		float cirrus = smoothstep(0.55, 0.85, ci) * 0.45;
		col = mix(col, cl_lit * 0.95, cirrus * fade);

		// cumulus
		vec2 pq = p * 1.1 + cloud_offset;
		float n = fbm(pq, 6);
		float thr = 1.0 - cloud_coverage;
		float c = smoothstep(thr - 0.12, thr + 0.22, n);
		float n2 = fbm(pq + sd.xz * 0.06, 6);
		float lit = clamp(0.55 + (n - n2) * 4.0, 0.0, 1.0);
		vec3 ccol = mix(cl_dark, cl_lit, lit);
		ccol += sun_col * pow(max(cs, 0.0), 6.0) * 0.8 * (1.0 - c) * above;   // silver lining at thin edges
		col = mix(col, ccol, c * fade * 0.95);
	}

	COLOR = col * exposure;
}
