// crt_screen.glsl — 入力0（信号＋にじみ光）を、ブラウン管の画面にする
// 走査線の暗い縞・行ごとの明るさのむら・ときどき走る明るい横線・粒・周辺減光・上端の明るい線

uniform float uTime;
uniform float uScan;     // 走査線の縞の濃さ (0..1)
uniform float uPeriod;   // 縞の周期（720 行のときの画素）
uniform float uDecay;    // 傷み（0..1）。縞・むら・横線・粒・ちらつきが強まる

out vec4 fragColor;

float hash(float n) { return fract(sin(n) * 43758.5453); }
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

void main() {
	vec2 res = uTD2DInfos[0].res.zw;
	vec2 uv = vUV.st;
	vec3 col = texture(sTD2DInputs[0], uv).rgb;
	float k = min(res.x, res.y) / 720.;   // 短辺 720 画素のときを 1 とする
	float D = uDecay;
	float y = uv.y * res.y;
	float line = floor(uv.y * res.y / k);
	float fr = floor(uTime * 30.);

	// 走査線の縞
	float s = .5 + .5 * cos(6.2831853 * y / (uPeriod * k));
	col *= 1. - min(.9, uScan * (1. + .5 * D)) * s;

	// 行ごとの明るさのむら（フレームごとに変わる）
	col *= 1. + .2 * (1. + 2. * D) * (hash(line * 1.7 + fr * 3.1) - .5);   // D=0 で .9〜1.1
	col *= 1. - .15 * D * hash(fr * .37);        // 画面全体のちらつき

	// ときどき走る明るい横線
	float streak = step(.997 - .012 * D, hash(line + fr * 11.));
	col += streak * vec3(.25, .3, .6) * (.5 + .5 * hash2(vec2(uv.x * 40., fr)));

	// 粒
	col += (hash2(uv * res + fr) - .5) * .06 * (1. + 3. * D);

	// 周辺減光
	vec2 d = uv - .5;
	col *= 1. - dot(d * vec2(1.1, 1.3), d * vec2(1.1, 1.3)) * .9;

	// 上端の明るい線（元の動画の上端にある）
	col += vec3(.35, .45, .9) * smoothstep(3. * k, 0., res.y - y) * .8;

	fragColor = TDOutputSwizzle(vec4(max(col, 0.), 1.));
}
