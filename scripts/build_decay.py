"""
build_decay.py
==============
作品「再生するたびに傷む記録」。build_crt の再現をそのまま 1 周目の録画にし、
score/decay.json（傷みの台本。音の render_audio.mjs と同じもの）に沿って 8 周ぶん傷ませる。

  crt_clock（Constant CHOP: t, tl, d, splice, end, dy0, dy1, ds）← crt_tick（Execute DAT）が毎フレーム書く
    t     作品の時刻（秒）。書き出し中は フレーム番号/60、それ以外は再生時刻を作品の長さで回す
    tl    ループの中の時刻（花の動き）。どの周も同じ録画を流す
    d     傷み D(t) = (t / decayEnd) ^ pow
    splice 周の頭のつなぎ目（1 → 0）
    end   最後の余韻（0 → 1）
    dy0, dy1, ds  いま起きている途切れの帯（y0, y1, 強さ）
  build_crt(res=1280x960, t/tl を crt_clock から) ＋ シェーダーに uDecay / uDrop / uSplice / uEnd
  crt_rec（Movie File Out、ProRes 60fps）: op('crt_tick').module.start_render() で書き出す

実行（TD の HTTP exec / Textport）:
  P='<repo>/scripts/build_decay.py'
  g=dict(globals()); g['__file__']=P; exec(open(P).read(), g); g['build_decay']()
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import td  # noqa: E402
import td_build as tb  # noqa: E402

ROOT = os.path.dirname(HERE)
SPEC = os.path.join(ROOT, 'score', 'decay.json')
OUT = os.path.join(ROOT, 'out', 'decay_video.mov')
RES = (1280, 960)        # 4:3。TouchDesigner Non-Commercial の上限（1280）に収める
# 縦長（Instagram・TikTok）: 720×1280 で書き出して 1080×1920 に拡大する。花は中央に、少し引く
PORTRAIT = dict(res=(720, 1280), out=os.path.join(ROOT, 'out', 'decay_portrait_video.mov'), cx=0.0, cy=-0.3, cam_tz=2.6)
FPS = 60

TICK = r'''
import json, math
SPEC = json.load(open(__SPEC__))
FPS = __FPS__
L, END, TAIL, POW = SPEC['loopSec'], SPEC['decayEnd'], SPEC['tail'], SPEC['pow']
TOTAL = SPEC['totalSec']
DROPS = SPEC['dropouts']

def values(t):
    d = min(1., max(0., t / END)) ** POW
    k = int(t // L)
    u = t - k * L
    splice = math.exp(-u / .12) if (1 <= k < SPEC['loops'] and u < .8) else 0.
    end = min(1., max(0., (t - END) / TAIL))
    dy0 = dy1 = ds = 0.
    for o in DROPS:
        if o['t'] <= t <= o['t'] + o['dur']:
            dy0, dy1, ds = o['y0'], o['y1'], o['depth']
            break
    return dict(t=t, tl=(t % L), d=d, splice=splice, end=end, dy0=dy0, dy1=dy1, ds=ds)

def set_clock(t):
    c = op('crt_clock')
    for i, (name, v) in enumerate(values(t).items()):
        getattr(c.par, 'const%dname' % i).val = name
        getattr(c.par, 'const%dvalue' % i).val = v

def start_render(seconds=None):
    n = int(round((seconds or TOTAL) * FPS))
    # この呼び出しのフレームで t=0 が 1 枚録られる。次のフレームからは t=1/60, 2/60, ...（0 を重ねない）
    me.store('render', {'f': 1, 'n': n})
    project.realTime = False
    set_clock(0.)
    op('crt_rec').par.record = True
    return n

def stop_render():
    op('crt_rec').par.record = False
    me.unstore('render')
    project.realTime = True

def onFrameStart(frame):
    hold = me.fetch('hold', None)                  # 確認用: その時刻で止める
    if hold is not None:
        set_clock(hold)
        return
    r = me.fetch('render', None)
    if r is None:
        set_clock(absTime.seconds % TOTAL)
        return
    if r['f'] >= r['n']:
        stop_render()
        return
    set_clock(r['f'] / FPS)
    r['f'] += 1
    me.store('render', r)
'''


def build_decay(res=RES, out=OUT, cx=0.35, cy=0.0, cam_tz=2.2):
    """横長: build_decay()。縦長: build_decay(**PORTRAIT)"""
    p = tb.get_parent('/project1')
    spec = json.load(open(SPEC))
    P = os.path.join(HERE, 'build_crt.py')
    g = dict(globals())
    g['__file__'] = P
    exec(open(P).read(), g)
    c = "op('crt_clock')"
    g['build_crt'](
        res=res, t=f"{c}['t']", tl=f"{c}['tl']",
        signal_extra=[('uDecay', f"{c}['d']"), ('uDrop', (f"{c}['dy0']", f"{c}['dy1']", f"{c}['ds']", 0)),
                      ('uSplice', f"{c}['splice']"), ('uEnd', f"{c}['end']")],
        screen_extra=[('uDecay', f"{c}['d']")], cx=cx, cy=cy, cam_tz=cam_tz)

    clock = tb.ensure(p, 'crt_clock', 'constantCHOP', -800, -100)
    clock.seq.const.numBlocks = 8
    tick = tb.ensure(p, 'crt_tick', 'executeDAT', -800, -250,
                     text=TICK.replace('__SPEC__', repr(SPEC)).replace('__FPS__', str(FPS)))
    tb.set_pars(tick, {'framestart': True, 'active': True})
    tick.module.set_clock(0.)
    tb.ensure(p, 'crt_rec', 'moviefileoutTOP', 850, 300, inputs=['crt_out'], pars={
        'type': 'movie', 'videocodec': 'prores', 'fps': FPS, 'record': False, 'file': out})
    return {'ok': True, 'totalSec': spec['totalSec'], 'frames': round(spec['totalSec'] * FPS),
            'clock': [ch.name for ch in clock.chans()],
            'errors': {n.name: n.errors() for n in p.children if n.name.startswith('crt_') and n.errors()}}
