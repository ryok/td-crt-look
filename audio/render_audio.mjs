// render_audio.mjs — 4 小節のループを式で作り、score/decay.json の傷み D(t) と途切れに沿って傷ませながら 8 回鳴らす
//   node audio/render_audio.mjs [score/decay.json] [out/decay.wav]
// あわせて傷む前のループ（out/loop_clean.wav）も書く。48kHz・16bit・ステレオ。

import fs from 'node:fs';
import path from 'node:path';

const specPath = process.argv[2] ?? 'score/decay.json';
const outPath = process.argv[3] ?? 'out/decay.wav';
const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
const SR = 48000;
const BEAT = 60 / spec.bpm;
const L = spec.loopSec;
const NL = Math.round(L * SR);
const TAU = Math.PI * 2;
const D = (t) => Math.min(1, Math.max(0, t / spec.decayEnd)) ** spec.pow;

let s = 12345;
const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
const mtof = (m) => 440 * 2 ** ((m - 69) / 12);

// ステム（ループ 1 周ぶん、ステレオ）: kick / perc（スネアとハット）/ bass / keys / bell
const stem = () => [new Float32Array(NL), new Float32Array(NL)];
const S = { kick: stem(), perc: stem(), bass: stem(), keys: stem(), bell: stem() };
const add = (st, t0, len, fn, pan = 0) => {      // fn(t) を t0 秒から len 秒ぶん足す（ループの頭に巻き戻す）
  const i0 = Math.round(t0 * SR), n = Math.round(len * SR);
  const gl = Math.cos((pan + 1) * Math.PI / 4), gr = Math.sin((pan + 1) * Math.PI / 4);
  for (let i = 0; i < n; i++) {
    const v = fn(i / SR), j = (i0 + i) % NL;
    st[0][j] += v * gl; st[1][j] += v * gr;
  }
};

// 和音（D マイナー）。1 小節に 1 つ
const CH = [
  { root: 38, notes: [53, 57, 60, 64, 65] },    // Dm9: F A C E F（D は bass）
  { root: 34, notes: [50, 53, 57, 62] },         // Bbmaj7: D F A D
  { root: 31, notes: [50, 53, 57, 58, 62] },     // Gm9: D F A Bb D
  { root: 33, notes: [52, 55, 61, 64] },         // A7: E G C# E
];

const kick = (t) => {
  const ph = TAU * (46 * t + 80 * (1 - Math.exp(-t * 28)) / 28);
  return Math.sin(ph) * Math.exp(-t * 7) * 0.9 + (rnd() - 0.5) * Math.exp(-t * 400) * 0.3;
};
let lp = 0;
const snare = (t) => {
  const n = rnd() - 0.5; lp += 0.35 * (n - lp);
  return (n - lp) * Math.exp(-t * 16) * 0.55 + Math.sin(TAU * 190 * t) * Math.exp(-t * 30) * 0.25;
};
let hp = 0;
const hat = (t) => { const n = rnd() - 0.5; const y = n - hp; hp = n; return y * Math.exp(-t * 70) * 0.22; };
const epiano = (f) => (t) => {
  const I = 1.4 * Math.exp(-t * 3) + 0.15;
  const a = Math.min(1, t / 0.004) * Math.exp(-t * 1.1);
  return Math.sin(TAU * f * t + I * Math.sin(TAU * f * t)) * a * (1 + 0.15 * Math.sin(TAU * 4.5 * t)) * 0.09;
};
const bassv = (f) => (t) => {
  const a = Math.min(1, t / 0.006) * Math.exp(-t * 1.6);
  return Math.tanh(1.6 * (Math.sin(TAU * f * t) + 0.25 * Math.sin(TAU * 2 * f * t))) * a * 0.42;
};
const bell = (f) => (t) => {
  const a = Math.min(1, t / 0.002);
  return (Math.sin(TAU * f * t) * Math.exp(-t * 2.2) + 0.4 * Math.sin(TAU * f * 2.76 * t) * Math.exp(-t * 5)) * a * 0.12;
};

for (let bar = 0; bar < spec.bars; bar++) {
  const b0 = bar * spec.beatsPerBar * BEAT, c = CH[bar];
  const kicks = bar % 2 === 0 ? [0, 1.75, 2.5] : [0, 2.5, 3.25];
  for (const k of kicks) add(S.kick, b0 + k * BEAT, 0.6, kick);
  for (const k of [1, 3]) add(S.perc, b0 + k * BEAT + 0.012, 0.3, snare);
  for (let e = 0; e < 8; e++) {
    const sw = e % 2 ? 0.16 * BEAT : 0;          // スウィング
    add(S.perc, b0 + e * 0.5 * BEAT + sw, 0.1, (t) => hat(t) * (e % 2 ? 0.6 : 1), 0.3);
  }
  add(S.bass, b0, 1.9 * BEAT, bassv(mtof(c.root)));
  add(S.bass, b0 + 2.5 * BEAT, 1.4 * BEAT, bassv(mtof(c.root + (bar === 3 ? 7 : 12))));
  c.notes.forEach((m, i) => {
    add(S.keys, b0 + i * 0.008, 1.6 * BEAT, epiano(mtof(m)), -0.3 + 0.15 * i);
    add(S.keys, b0 + 1.5 * BEAT + i * 0.006, 2.4 * BEAT, (t) => epiano(mtof(m))(t) * 0.7, -0.3 + 0.15 * i);
  });
}
// 花の動機（D マイナーペンタトニックの鐘）
for (const [beat, m] of [[0.5, 81], [1.5, 77], [2, 79], [6.5, 84], [8.5, 81], [9.5, 77], [10, 74], [14.5, 72], [15, 74]]) {
  add(S.bell, beat * BEAT, 2.5, bell(mtof(m)), 0.4 * Math.sin(beat));
}

// 傷み
const total = Math.round(spec.totalSec * SR);
const out = [new Float32Array(total), new Float32Array(total)];
const read = (st, ch, pos) => {                     // ループを線形補間で読む
  const x = ((pos % L) + L) % L * SR, i = Math.floor(x), f = x - i;
  return st[ch][i % NL] * (1 - f) + st[ch][(i + 1) % NL] * f;
};
const drops = spec.dropouts;
let di = 0;
const lpS = [[0, 0], [0, 0]];
let hissLp = 0, wowNoise = 0;
for (let i = 0; i < total; i++) {
  const t = i / SR;
  const d = D(t);
  const end = t > spec.decayEnd ? Math.min(1, (t - spec.decayEnd) / spec.tail) : 0;   // 余韻: 音が消える
  wowNoise += 0.0005 * ((rnd() - 0.5) - wowNoise);
  const delay = 0.003 + d * (0.004 * Math.sin(TAU * 0.55 * t) + 0.0006 * Math.sin(TAU * 6.8 * t) + 0.08 * wowNoise);
  const pos = t - delay;
  const g = { kick: 1, perc: (1 - d) ** 0.7, bass: (1 - d) ** 0.5, keys: (1 - d) ** 0.9, bell: (1 - d) ** 1.1 };
  // 途切れとつなぎ目
  while (di < drops.length && drops[di].t + drops[di].dur < t) di++;
  let gate = 1;
  for (let j = di; j < drops.length && drops[j].t <= t; j++) {
    const o = drops[j], u = t - o.t;
    if (u <= o.dur) gate = Math.min(gate, 1 - o.depth * 0.92 * Math.min(1, u / 0.004, (o.dur - u) / 0.004));
  }
  const k = Math.floor(t / L), u = t - k * L;
  if (k >= 1 && k < spec.loops && u < 0.03) gate *= 1 - 0.8 * d * Math.sin(Math.PI * u / 0.03);
  const fc = 250 + 17000 * (1 - d) ** 2.5;
  const a = 1 - Math.exp(-TAU * fc / SR);
  const drive = 1 + 2.5 * d;
  const vals = [0, 0];
  for (let ch = 0; ch < 2; ch++) {
    let v = 0;
    for (const name in S) v += g[name] * read(S[name], ch, pos);
    lpS[ch][0] += a * (v - lpS[ch][0]);
    lpS[ch][1] += a * (lpS[ch][0] - lpS[ch][1]);
    vals[ch] = Math.tanh(lpS[ch][1] * drive) / Math.tanh(drive) * gate * (1 - end);
  }
  const mid = (vals[0] + vals[1]) / 2, side = (vals[0] - vals[1]) / 2 * (1 - d);
  hissLp += 0.6 * ((rnd() - 0.5) - hissLp);
  const hiss = hissLp * (0.004 + 0.05 * d ** 1.2) * (1 - end);
  out[0][i] = mid + side + hiss;
  out[1][i] = mid - side + hiss;
}

const writeWav = (file, chans, n) => {
  let peak = 0;
  for (const c of chans) for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(c[i]));
  const gain = 0.89 / (peak || 1);
  const buf = Buffer.alloc(44 + n * 4);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 4, 4); buf.write('WAVEfmt ', 8);
  buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22);
  buf.writeUInt32LE(SR, 24); buf.writeUInt32LE(SR * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * 4, 40);
  let nan = 0;
  for (let i = 0; i < n; i++) for (let ch = 0; ch < 2; ch++) {
    let v = chans[ch][i] * gain; if (!Number.isFinite(v)) { nan++; v = 0; }
    buf.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(v * 32767))), 44 + (i * 2 + ch) * 2);
  }
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, buf);
  console.log(`${file}: ${(n / SR).toFixed(2)}s peak(before gain)=${peak.toFixed(3)} gain=${gain.toFixed(3)} nan=${nan}`);
};

const clean = [new Float32Array(NL), new Float32Array(NL)];
for (const name in S) for (let ch = 0; ch < 2; ch++) for (let i = 0; i < NL; i++) clean[ch][i] += S[name][ch][i];
writeWav(path.join(path.dirname(outPath), 'loop_clean.wav'), clean, NL);
writeWav(outPath, out, total);
