"""
build_crt.py
============
r/TouchDesigner「Made a new crt look on td」(u/Foolishzombie, 2026-11-21) の見た目を
/project1 に組む（再現）。元の動画は花の映像に CRT 風の処理をかけたもの。
花の映像は手元に無いので、花（菊のような八重咲き）を 3D で作ってレンダーし、それに処理をかける。

  crt_geo（花びら＝つぶした球をインスタンスで 600 枚）─ crt_cam / crt_light ─► crt_render
  crt_render ─► crt_signal（GLSL: 走査線の横ずれ・輪郭・色の傾斜・色にじみ・背景のむら）
             ─► crt_bloom_blur ─ crt_bloom_lvl ┐
             ─────────────────────────────────┴► crt_bloom_add ─► crt_screen（GLSL: 縞・むら・粒・減光）─► crt_out

シェーダーは td/crt_signal.glsl・td/crt_screen.glsl。ビルドのたびにファイルから読み込む。

実行（TD の HTTP exec / Textport）:
  P='<repo>/scripts/build_crt.py'
  g=dict(globals()); g['__file__']=P; exec(open(P).read(), g); g['build_crt']()
"""

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import td  # noqa: E402
import td_build as tb  # noqa: E402

RES = (922, 720)          # 元の動画と同じ
PREFIX = 'crt_'
TD_DIR = os.path.join(os.path.dirname(HERE), 'td')
N_PETALS = 600


def petal_table(seed=3):
    """花びらの向き・長さ・太さの表（tx..sz）。正面（+Z）を向いた八重咲き。"""
    rnd = random.Random(seed)
    rows = [['tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz']]
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(N_PETALS):
        k = (i + .5) / N_PETALS
        th = math.radians(105) * math.sqrt(k)          # 中心ほど密に、外へ開く
        ph = i * golden
        th += rnd.uniform(-.06, .06)
        ph += rnd.uniform(-.08, .08)
        dx, dy, dz = math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)
        a = -math.asin(max(-1, min(1, dy)))
        b = math.atan2(dx, dz)
        length = (.25 + .85 * k ** .7) * rnd.uniform(.85, 1.1)
        width = (.06 + .09 * k) * rnd.uniform(.8, 1.2)
        rows.append(['0', '0', '0', f'{math.degrees(a):.3f}', f'{math.degrees(b):.3f}',
                     f'{rnd.uniform(0, 180):.2f}', f'{width:.4f}', f'{width * .25:.4f}', f'{length / 2:.4f}'])
    return rows


def _glsl(p, name, src_file, x, y, inp, uniforms, res):
    """uniforms=[(名前, 値)]。値は数・式の文字列・または 4 成分のタプル（vec4）"""
    dat = tb.ensure(p, name + '_px', 'textDAT', x, y - 150,
                    text=open(os.path.join(TD_DIR, src_file)).read())
    n = tb.ensure(p, name, 'glslTOP', x, y, res=res, inputs=[inp],
                  pars={'pixeldat': dat.name, 'format': 'rgba16float'})
    n.seq.vec.numBlocks = max(n.seq.vec.numBlocks, len(uniforms))
    for i, (uname, val) in enumerate(uniforms):
        setattr(n.par, f'vec{i}name', uname)
        vals = val if isinstance(val, tuple) else (val,)
        for comp, v in zip('xyzw', vals):
            par = getattr(n.par, f'vec{i}value{comp}')
            if isinstance(v, str):
                par.expr = v
            else:
                par.val = v
    return n


def build_crt(res=RES, t='absTime.seconds', tl='absTime.seconds', signal_extra=(), screen_extra=(),
              cx=0.35, cy=0.0, cam_tz=2.2):
    """res: 出力の解像度。cx, cy: 花の中心の位置（横長は右寄り、縦長は中央）。cam_tz: カメラの距離。t: シェーダーの時刻の式。tl: 花の動きの時刻の式（作品ではループ内の時刻）。
    signal_extra / screen_extra: 各シェーダーに足す uniform（作品の傷み。build_decay.py が渡す）"""
    p = tb.get_parent('/project1')
    for c in list(p.children):
        if c.valid and c.name.startswith(PREFIX):   # 先に消した OP のドックが消えていることがある
            c.destroy()

    # 花びらの表
    tbl = tb.ensure(p, 'crt_petals', 'tableDAT', -800, 300)
    tbl.clear()
    for r in petal_table():
        tbl.appendRow(r)

    # 花（インスタンス）
    geo = tb.ensure(p, 'crt_geo', 'geometryCOMP', -600, 300)
    for c in list(geo.children):
        c.destroy()
    sph = geo.create(td.sphereSOP, 'petal')
    sph.par.rows, sph.par.cols = 8, 14
    sph.par.tz = 1                      # 根元を原点に（0..2 に伸びる）
    sph.render = sph.display = True
    # 花びらの筋（UV の u 方向に細かく、v 方向にゆるく変わるノイズ）。輪郭検出で細い線になる
    tb.ensure(p, 'crt_petal_tex', 'noiseTOP', -800, 150, res=(512, 512),
              pars={'period': 1, 'harmon': 3, 'amp': .5, 'offset': .55,
                    'sx': 18, 'sy': .6})
    mat = tb.ensure(p, 'crt_mat', 'phongMAT', -600, 150,
                    pars={'colormap': 'crt_petal_tex', 'diffr': 1, 'diffg': 1, 'diffb': 1, 'specr': .6, 'specg': .6, 'specb': .6,
                          'shininess': 30})
    tb.set_pars(geo, {
        'instancing': True, 'instanceop': tbl.name,
        'instancetx': 'tx', 'instancety': 'ty', 'instancetz': 'tz',
        'instancerx': 'rx', 'instancery': 'ry', 'instancerz': 'rz',
        'instancesx': 'sx', 'instancesy': 'sy', 'instancesz': 'sz',
        'material': mat.name,
        # ゆっくり回りながら、画面の右寄りを漂う（元の動画の構図）
        'tx': ('expr', f'{cx} + 0.15*math.sin(({tl})*0.11)'),
        'ty': ('expr', f'{cy} + 0.15*math.sin(({tl})*0.07)'),
        'rx': ('expr', f'18*math.sin(({tl})*0.17)'),
        'ry': ('expr', f'-35 + 15*math.sin(({tl})*0.13)'),
        'rz': ('expr', f'({tl})*7'),
    })
    tb.ensure(p, 'crt_cam', 'cameraCOMP', -600, 0, pars={'tz': cam_tz, 'fov': 50})
    tb.ensure(p, 'crt_light', 'lightCOMP', -600, -150, pars={'tx': 2, 'ty': 3, 'tz': 5})
    tb.ensure(p, 'crt_render', 'renderTOP', -400, 300, res=res,
              pars={'camera': 'crt_cam', 'geometry': 'crt_geo', 'lights': 'crt_light',
                    'antialias': '4x'})

    _glsl(p, 'crt_signal', 'crt_signal.glsl', -200, 300, 'crt_render',
          [('uTime', t), ('uJitter', 4.0), ('uCA', 2.0), ('uEdge', 1.1), ('uFill', .12), *signal_extra], res)
    # 画素で決めた量（ずれ・にじみ・縞の周期・にじみ光）は、720 行のときの値。シェーダー側で 短辺/720 倍する（縦長でも画素の細かさを横長と揃える）
    tb.ensure(p, 'crt_bloom_blur', 'blurTOP', 0, 450, inputs=['crt_signal'], pars={'size': 28 * min(res) / 720})
    tb.ensure(p, 'crt_bloom_lvl', 'levelTOP', 150, 450, inputs=['crt_bloom_blur'], pars={'brightness1': .45})
    tb.ensure(p, 'crt_bloom_add', 'compositeTOP', 300, 300, inputs=['crt_signal', 'crt_bloom_lvl'],
              pars={'operand': 'add'})
    _glsl(p, 'crt_screen', 'crt_screen.glsl', 450, 300, 'crt_bloom_add',
          [('uTime', t), ('uScan', .5), ('uPeriod', 3.0), *screen_extra], res)
    out = tb.ensure(p, 'crt_out', 'nullTOP', 650, 300, inputs=['crt_screen'])
    return {'ok': True, 'out': out.path,
            'errors': {c.name: c.errors() for c in p.children if c.name.startswith(PREFIX) and c.errors()}}
