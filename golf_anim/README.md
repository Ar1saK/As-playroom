# ゴルフアニメ（プロフィールムービー用）

## 中身
- `src/swing_01.png`〜`swing_18.png` … スイングのイラスト（受け取った順の番号）
- `src/ball_1.png`〜`ball_5.png` … ボールが迫ってくるイラスト
- `src/impact_track_5s.wav` … 実写動画から切り出したインパクト音（1.625秒の位置に配置済み）
- `tools/build.py` … 上の素材から完成動画をすべて作り直すスクリプト

## 作り直し方
```
python3 golf_anim/tools/build.py golf_anim/out
```
必要なもの: Python 3（Pillow, numpy）と ffmpeg

## 調整ポイント（build.py 内）
- `SWING_ORDER` … スイングの並び順・止める長さ
- `SC`, `ox`, `oy` … オーバーレイでの2人の大きさ・位置
- `T_AWAY`, `T_CUT` など … ボールが奥へ飛ぶ時間、迫ってくる場面への切り替えタイミング
