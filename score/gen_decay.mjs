// gen_decay.mjs — 作品の時間と「傷み」の台本を作る（唯一の正）。音（render_audio.mjs）と絵（TD の build_decay.py）の両方がこれを読む
//   node score/gen_decay.mjs [seed=5] > score/decay.json
//
// 曲は 90BPM・4 小節のループを 8 回。傷みの量 D は 0（1 周目、元の録画のまま）→ 1（8 周目の終わり）。
//   D(t) = (t / T) ^ POW
// 途切れ（dropout）は周回が進むほど増える。同じ時刻・同じ長さで、音は落ち、絵はその帯の走査線が崩れる。

const seed = Number(process.argv[2] ?? 5);
let s = seed >>> 0;
const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);

const BPM = 90, BEATS = 4, BARS = 4, LOOPS = 8, POW = 1.3;
const L = (60 / BPM) * BEATS * BARS;          // 1 周の秒数（10.667 秒）
const TAIL = 2.0;                              // 最後の周のあとの余韻（音は消え、絵は砂嵐から黒へ）
const T = L * LOOPS;
const D = (t) => Math.min(1, Math.max(0, t / T)) ** POW;

const dropouts = [];
for (let k = 1; k < LOOPS; k++) {               // 1 周目は無傷
  const dk = D((k + 0.5) * L);
  const n = Math.round(7 * dk ** 1.4);
  for (let i = 0; i < n; i++) {
    const t0 = k * L + 0.3 + rnd() * (L - 0.9);
    const dur = 0.04 + rnd() * (0.08 + 0.35 * dk);
    const y0 = rnd() * 0.9;
    const h = 0.02 + rnd() * (0.06 + 0.3 * dk);
    dropouts.push({ t: +t0.toFixed(4), dur: +dur.toFixed(4), y0: +y0.toFixed(4), y1: +Math.min(1, y0 + h).toFixed(4), depth: +(0.5 + 0.5 * rnd()).toFixed(3) });
  }
}
dropouts.sort((a, b) => a.t - b.t);

console.log(JSON.stringify({
  seed, bpm: BPM, beatsPerBar: BEATS, bars: BARS, loops: LOOPS, loopSec: +L.toFixed(6), tail: TAIL,
  totalSec: +(T + TAIL).toFixed(6), decayEnd: +T.toFixed(6), pow: POW,
  note: 'D(t) = clamp(t / decayEnd, 0, 1) ^ pow。周の頭（t = k * loopSec）でテープのつなぎ目の乱れ（強さ D）',
  dropouts,
}, null, 1));
