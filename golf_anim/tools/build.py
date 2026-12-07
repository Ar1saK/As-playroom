"""ゴルフアニメを素材から作り直すスクリプト。
使い方:  python3 golf_anim/tools/build.py [出力フォルダ]
必要: Python3 + Pillow + numpy, ffmpeg
出力:
  golf_swing.mp4                 … 背景あり版（スイング→ボールが迫る→白）
  golf_swing_alpha.mov           … 上の背景透過版（ProRes 4444）
  golf_overlay_1080p_alpha.mov   … プロフィールムービー用オーバーレイ（1920x1080・透過）
  golf_overlay_preview.mp4       … 上のオーバーレイを仮背景に重ねた確認用
"""
import os, sys, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'src')
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)
TMP = tempfile.mkdtemp(prefix='golf_')
SW, SH = 1670, 940

# スイングの並び順（swing_XX の番号）。1 と 18 は止めるために繰り返す
SWING_ORDER = [1, 1, 1, 1, 2, 7, 4, 9, 8, 5, 6, 12, 3, 11, 10, 15, 14, 13, 16, 17, 18, 18, 18, 18, 18, 18]
IMPACT_T = 13 / 8          # インパクト（swing_11）の時刻（秒）

def ff(*args): subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *args], check=True)

# ---------- 1. 連番フレーム（8fps） ----------
seq = os.path.join(TMP, 'seq'); os.makedirs(seq)
frames = [Image.open(f'{SRC}/swing_{n:02d}.png').convert('RGB').resize((SW, SH)) for n in SWING_ORDER]
frames += [Image.open(f'{SRC}/ball_{k}.png').convert('RGB').resize((SW, SH)) for k in range(1, 6)]
white = Image.new('RGB', (SW, SH), 'white')
frames.append(Image.blend(frames[-1], white, 0.5))
frames += [white] * 8
for i, f in enumerate(frames, 1): f.save(f'{seq}/{i:03d}.png')
N_SWING = len(SWING_ORDER)  # 26 → ボールは 27..31

# ---------- 2. 背景透過（色で背景を判定） ----------
def key(img):
    hsv = np.asarray(img.convert('HSV')).astype(int)
    h, s = hsv[..., 0], hsv[..., 1]
    bg = (h >= 36) & (h <= 165) & (s >= 38)          # 空色・緑系 = 背景
    m = Image.fromarray((~bg).astype(np.uint8) * 255, 'L')
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    a = np.asarray(m).copy()
    a[700:800, 90:190] = 0; a[700:800, 1490:1590] = 0  # 白いティーマーカーを除去
    out = img.convert('RGBA'); out.putalpha(Image.fromarray(a).filter(ImageFilter.GaussianBlur(0.8)))
    return out
alpha = os.path.join(TMP, 'alpha'); os.makedirs(alpha)
alpha_frames = [key(f) for f in frames]
for i, f in enumerate(alpha_frames, 1): f.save(f'{alpha}/{i:03d}.png')

audio = f'{SRC}/impact_track_5s.wav'
ff('-framerate', '8', '-i', f'{seq}/%03d.png', '-i', audio, '-map', '0:v', '-map', '1:a',
   '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', '-b:a', '192k',
   '-shortest', '-movflags', '+faststart', f'{OUT}/golf_swing.mp4')
ff('-framerate', '8', '-i', f'{alpha}/%03d.png', '-i', audio, '-map', '0:v', '-map', '1:a',
   '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-c:a', 'pcm_s16le',
   '-shortest', f'{OUT}/golf_swing_alpha.mov')

# ---------- 3. プロフィールムービー用オーバーレイ（1920x1080・24fps） ----------
W, H, FPS, SC = 1920, 1080, 24, 0.48
sw, sh = int(SW * SC), int(SH * SC); ox, oy = -40, H - sh + 10
small = {}
def scene(n):
    if n not in small: small[n] = alpha_frames[n - 1].resize((sw, sh), Image.LANCZOS)
    return small[n]
ball = alpha_frames[N_SWING + 3].crop((571, 153, 1098, 692))      # ball_4 の球だけ
bm = Image.new('L', ball.size, 0); ImageDraw.Draw(bm).ellipse((2, 2, ball.size[0] - 3, ball.size[1] - 3), fill=255)
ball.putalpha(Image.fromarray(np.minimum(np.asarray(ball)[..., 3], np.asarray(bm))))
shots = [alpha_frames[N_SWING + k].resize((W, H), Image.LANCZOS) for k in range(5)]  # 背景なしのボール
tee = (ox + 1152 * SC, oy + 858 * SC)
T_AWAY, T_CUT, T_SHOT, T_BLEND, T_HOLD, T_FADE = 0.875, 2.75, 5 / 8, 1 / 8, 0.375, 0.6
T_WHITE = T_CUT + T_SHOT + T_BLEND; total = T_WHITE + T_HOLD + T_FADE
def bez(p0, p1, p2, u): return tuple((1 - u) ** 2 * a + 2 * (1 - u) * u * b + u * u * c for a, b, c in zip(p0, p1, p2))
ov = os.path.join(TMP, 'ov'); os.makedirs(ov)
for i in range(int(round(total * FPS))):
    t = i / FPS; fr = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if t < T_CUT:
        fr.alpha_composite(scene(min(int(t * 8) + 1, N_SWING)), (ox, oy))
        if IMPACT_T <= t < IMPACT_T + T_AWAY:            # ボールが奥へ飛んでいく
            u = (t - IMPACT_T) / T_AWAY
            cx, cy = bez(tee, (640, 470), (700, 760), u)
            d = max(2, int(round(2 * (7.5 * (1 - u) + 1.8 * u))))
            b = ball.resize((d, d), Image.LANCZOS)
            if u > 0.8: b.putalpha(b.getchannel('A').point(lambda a: int(a * (1 - u) / 0.2)))
            fr.alpha_composite(b, (int(cx - d / 2), int(cy - d / 2)))
    elif t < T_CUT + T_SHOT:                             # ボールだけが迫ってくる
        fr.alpha_composite(scene(N_SWING), (ox, oy)); fr.alpha_composite(shots[min(int((t - T_CUT) * 8), 4)])
    elif t < T_WHITE:
        fr.alpha_composite(scene(N_SWING), (ox, oy)); fr.alpha_composite(shots[4])
        fr.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, 128)))
    else:                                                # 白 → フェードアウト
        a = 1.0 if t < T_WHITE + T_HOLD else max(0, 1 - (t - T_WHITE - T_HOLD) / T_FADE)
        fr = Image.new('RGBA', (W, H), (255, 255, 255, int(255 * a)))
    fr.save(f'{ov}/{i:04d}.png')
w = wave.open(audio); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16)
y = np.zeros(int(sr * total), np.int16); y[:min(len(x), len(y))] = x[:len(y)]
ov_wav = os.path.join(TMP, 'ov.wav'); o = wave.open(ov_wav, 'wb')
o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(y.tobytes()); o.close()
ff('-framerate', '24', '-i', f'{ov}/%04d.png', '-i', ov_wav, '-map', '0:v', '-map', '1:a',
   '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-c:a', 'pcm_s16le',
   '-shortest', f'{OUT}/golf_overlay_1080p_alpha.mov')
bg = Image.new('RGB', (W, H), (246, 240, 230)); d = ImageDraw.Draw(bg)
try: font = ImageFont.truetype('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', 40)
except OSError: font = ImageFont.load_default()
d.rounded_rectangle((980, 140, 1780, 740), 30, fill=(225, 215, 200))
d.text((1380, 440), 'Photo', font=font, fill=(150, 140, 125), anchor='mm')
d.text((420, 200), 'Profile', font=font, fill=(120, 100, 80), anchor='mm')
bgp = os.path.join(TMP, 'bg.png'); bg.save(bgp)
ff('-loop', '1', '-framerate', '24', '-i', bgp, '-framerate', '24', '-i', f'{ov}/%04d.png', '-i', ov_wav,
   '-filter_complex', '[0][1]overlay=shortest=1,format=yuv420p[v]', '-map', '[v]', '-map', '2:a',
   '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart',
   f'{OUT}/golf_overlay_preview.mp4')
print('done ->', OUT)
