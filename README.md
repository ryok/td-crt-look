# td-crt-look

## 作品（試作）: 再生するたびに傷む記録

同じ花の 4 小節（90BPM・10.7 秒）を 8 回再生し、1 周ごとに絵と音が同じ量だけ傷んでいく（87 秒）。傷みの量 D(t) と途切れの時刻は `score/decay.json` 1 つに書き、音と絵の両方がそれを読む。

- `node score/gen_decay.mjs [seed] > score/decay.json`: 台本。D(t) = (t/T)^1.3（T = 8 周）、途切れ（時刻・長さ・帯・深さ）は周が進むほど増える（seed 5 で 20 回）
- `node audio/render_audio.mjs`: 4 小節のループ（キック・スネア・ハット・ベース・FM のエレピ・鐘）を式で作り、D に沿って傷ませる → `out/decay.wav`（傷む前のループは `out/loop_clean.wav`）
  - 高域が落ちる（ローパス 17 kHz → 250 Hz）・テープの揺れ（wow/flutter）・ヒス・歪み・ステレオが狭まる・キック以外が消えていく。途切れの間は音量が落ち、周の頭（つなぎ目）で一瞬沈む
- `scripts/build_decay.py`（TD）: 再現（`build_crt`）をそのまま 1 周目の録画にして、シェーダーに D・途切れ・つなぎ目・余韻を渡す
  - 走査線のずれ・色にじみが強まる・面が消えて輪郭だけ残る・色が抜ける・縞と粒と横線が増える。途切れの間はその帯が砂嵐になり、つなぎ目で画面が縦に流れる。最後の 2 秒は砂嵐から黒へ
  - 書き出し: `op('/project1/crt_tick').module.start_render()` → `out/decay_video.mov`（ProRes・1280×960・60fps、t = フレーム番号/60 のオフライン描画）
  - 音と合わせる: `ffmpeg -i out/decay_video.mov -i out/decay.wav -c:v libx264 -crf 24 -pix_fmt yuv420p -c:a aac -b:a 320k -shortest out/decay.mp4`
  - 縦長（Instagram・TikTok）: `build_decay(**PORTRAIT)`（720×1280、花は中央）で書き出し、`ffmpeg -i out/decay_portrait_video.mov -i out/decay.wav -vf "scale=1080:1920:flags=lanczos,format=yuv420p" -c:v libx264 -crf 24 -c:a aac -b:a 320k -shortest out/decay-portrait.mp4`。シェーダーの画素の量は短辺 720 画素を 1 とするので、縦長でも横長と同じ細かさになる
- 解像度は 1280×960。TouchDesigner Non-Commercial の上限 1280 に収めた

## 再現

r/TouchDesigner「Made a new crt look on td」（u/Foolishzombie、2026-11-21）の見た目を TouchDesigner で再現する。
https://www.reddit.com/r/TouchDesigner/comments/1y215pp/made_a_new_crt_look_on_td/

元の動画（922×720・30fps・20 秒・音なし）は、花の映像に CRT 風の処理をかけたもの。投稿にノードやコードは無い（コメントでも「ノードを見せて」と頼まれている）ので、動画を見て組み直した。

## 再現（`scripts/build_crt.py`）

花の映像は手元に無いので、花（八重咲き）を 3D で作ってレンダーし、それに処理をかける。

1. 花: つぶした球を 600 枚インスタンスで並べる（黄金角で中心ほど密に）。花びらの筋は Noise TOP を色に貼る
2. `td/crt_signal.glsl`: 走査線ごとに横へずらす（細かいざらつき＋行をまたいで波打つ揺れ＋ときどき帯でずれる）→ 明るさの輪郭（Sobel）＋少しの面 → 色の傾斜（紺 → 青紫 → 水色 → 黄緑）→ R と B だけ左右にずらして取り直す（縁がピンクと水色に割れる）→ 背景に暗い雲状のむら
3. にじみ光: Blur → Level → 足し合わせ
4. `td/crt_screen.glsl`: 3 画素周期の走査線の縞・行ごとの明るさのむら・ときどき走る明るい横線・粒・周辺減光・上端の明るい線

実行（TD の Textport か MCP の exec）。作品は `build_crt.py` を `build_decay.py` に、`build_crt` を `build_decay` に替える:

```
P='<repo>/scripts/build_crt.py'
g=dict(globals()); g['__file__']=P; exec(open(P).read(), g); g['build_crt']()
```

- `project/crt_look.toe` は手元のスナップショット（git に入れない）。ネットワークはスクリプトから何度でも同じに組める
- `scripts/td_build.py` は ryok/td-organic-patterns の写し
- 比較: `out/compare.mp4`（左が元の動画、右が再現、各 12 秒）
