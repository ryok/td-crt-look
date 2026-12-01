// crt_signal.glsl — 入力0（レンダーした花）を「輪郭が光る、青紫の信号」にする
// 1) 走査線ごとに横へずらす（同期の乱れ）
// 2) 明るさの輪郭（Sobel）＋少しの面 → 0..1 の信号
// 3) 信号を色の傾斜（紺 → 青紫 → 水色 → 黄緑）に通す
// 4) R と B だけ左右にずらして取り直す（色にじみ。輪郭の縁がピンクと水色に割れる）
// 5) 背景に、ゆっくり動く暗い雲状のむら
// 作品（傷む記録）: uDecay（0..1）で 1)〜4) が強まり、面が消えて輪郭だけになり、色が抜ける。
//   uDrop = (y0, y1, 強さ, 0): 途切れ。その帯の走査線が大きくずれて砂嵐になる
//   uSplice: 周の頭のつなぎ目（1 → 0 に減衰）。画面が縦に流れる
//   uEnd: 最後の余韻（0 → 1）。砂嵐から黒へ
// 4 つとも 0 なら再現の見た目のまま。画素の量は 720 行のときの値で、短辺/720 倍する

uniform float uTime;
uniform float uJitter;   // 走査線のずれの大きさ（画素）
uniform float uCA;       // 色にじみの幅（画素）
uniform float uEdge;     // 輪郭の強さ
uniform float uFill;     // 面の明るさ
uniform float uDecay;
uniform vec4 uDrop;
uniform float uSplice;
uniform float uEnd;

out vec4 fragColor;

float hash(float n) { return fract(sin(n) * 43758.5453); }
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3. - 2. * f);
	return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + 1.), f.x), f.y);
}
float fbm(vec2 p) {
	float s = 0., a = .5;
	for (int i = 0; i < 5; i++) { s += a * vnoise(p); p *= 2.03; a *= .5; }
	return s;
}

float luma(vec2 uv) { return dot(texture(sTD2DInputs[0], uv).rgb, vec3(.299, .587, .114)); }

// 輪郭＋面の信号
float signal(vec2 uv, vec2 px) {
	float tl = luma(uv + px * vec2(-1, 1)), t = luma(uv + px * vec2(0, 1)), tr = luma(uv + px * vec2(1, 1));
	float l = luma(uv + px * vec2(-1, 0)), c = luma(uv), r = luma(uv + px * vec2(1, 0));
	float bl = luma(uv + px * vec2(-1, -1)), b = luma(uv + px * vec2(0, -1)), br = luma(uv + px * vec2(1, -1));
	float gx = (tr + 2. * r + br) - (tl + 2. * l + bl);
	float gy = (tl + 2. * t + tr) - (bl + 2. * b + br);
	float e = length(vec2(gx, gy));
	return clamp(e * uEdge * (1. - .1 * uDecay) - .05 * uDecay + c * uFill * (1. - uDecay), 0., 1.4);
}

vec3 ramp(float v) {
	vec3 c0 = vec3(.03, .04, .20);   // 紺
	vec3 c1 = vec3(.24, .24, .78);   // 青紫
	vec3 c2 = vec3(.35, .80, .98);   // 水色
	vec3 c3 = vec3(.62, 1.0, .55);   // 黄緑
	v = clamp(v, 0., 1.4);
	if (v < .35) return mix(c0, c1, v / .35);
	if (v < .65) return mix(c1, c2, (v - .35) / .3);
	return mix(c2, c3, clamp((v - .65) / .45, 0., 1.));
}

void main() {
	vec2 res = uTD2DInfos[0].res.zw;
	float k = min(res.x, res.y) / 720.;   // 短辺 720 画素のときを 1 とする
	vec2 px = 1. / res;
	vec2 uv = vUV.st;
	float D = uDecay;

	// つなぎ目: 画面が縦に流れる
	uv.y = fract(uv.y + uSplice * uSplice * .35 * D);
	float line = floor(uv.y * res.y / k);              // 走査線（短辺 720 本ぶんの細かさ。縦長 720×1280 なら 1280 本）

	// 走査線ごとの横ずれ: 細かいざらつき＋行をまたいで波打つ揺れ＋ときどき帯でまとめてずれる
	float fr = floor(uTime * 30.);
	float j = (hash(line + fr * 17.) - .5) * (.35 + 1.2 * D)
	        + (vnoise(vec2(line * .22, uTime * 3.)) - .5) * .9;
	float band = smoothstep(.75 - .35 * D, 1., vnoise(vec2(line * .02, uTime * (1.3 + 3. * D))));
	j += band * (vnoise(vec2(line * .3, uTime * 9.)) - .5) * 4.;
	float inDrop = step(uDrop.x, uv.y) * step(uv.y, uDrop.y) * uDrop.z;
	j += inDrop * (hash(line * 3.1 + fr) - .5) * 60.;
	uv.x += j * uJitter * (1. + 4. * pow(D, 1.5)) * k * px.x;

	vec2 ca = vec2(uCA * (1. + 3.5 * D) * k * px.x, 0.);
	vec2 spx = px * k;
	float sr = signal(uv + ca, spx);
	float sg = signal(uv, spx);
	float sb = signal(uv - ca, spx);
	vec3 col = vec3(ramp(sr).r, ramp(sg).g, ramp(sb).b);

	// 色が抜ける（灰色がかった青へ）
	float y = dot(col, vec3(.299, .587, .114));
	col = mix(col, vec3(y) * vec3(.8, .9, 1.2), .55 * D);

	// 背景の雲状のむら（暗い青〜紫）。傷むほど薄くなる
	float m = fbm(vUV.st * vec2(3., 2.4) + vec2(uTime * .03, -uTime * .02));
	m = smoothstep(.25, .75, m);
	vec3 bg = mix(vec3(.01, .015, .09), vec3(.16, .08, .40), m);
	col += bg * (1. - .6 * D);

	// 途切れの帯と最後の余韻: 砂嵐
	float snow = hash2(floor(vUV.st * res / k / vec2(2., 1.)) + fr * 7.13);
	vec3 sn = vec3(snow) * vec3(.6, .65, .85);
	col = mix(col, sn, clamp(inDrop * .85, 0., 1.));
	col = mix(col, sn * .8, smoothstep(0., .4, uEnd));
	col *= 1. - smoothstep(.4, 1., uEnd);

	fragColor = TDOutputSwizzle(vec4(col, 1.));
}
