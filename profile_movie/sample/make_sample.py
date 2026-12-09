"""プロフィールムービーのサンプル（ゴルフ → 車）を作る。
使い方: python3 profile_movie/sample/make_sample.py
写真枠・文字は仮。本番は Resolve で写真と文字を差し替える想定。"""
import os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont
HERE=os.path.dirname(os.path.abspath(__file__)); PM=os.path.dirname(HERE)
T=tempfile.mkdtemp(prefix='pm_'); W,H=1920,1080
PAPER=(246,240,230); INK=(90,74,58); SUB=(150,130,110); ACC=(176,150,118); PH=(228,218,203)
F='/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf'
def f(sz): return ImageFont.truetype(F,sz)
def photo(d,box,label='PHOTO'):
    d.rounded_rectangle(box,24,fill=PH)
    cx,cy=(box[0]+box[2])/2,(box[1]+box[3])/2
    d.text((cx,cy),label,font=f(34),fill=(178,165,148),anchor='mm')

# page 1: 新郎紹介
p1=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(p1)
d.text((150,170),'PROFILE',font=f(34),fill=ACC)
d.line((150,222,330,222),fill=ACC,width=2)
d.text((150,260),'新郎',font=f(40),fill=SUB)
d.text((150,315),'○○ ○○',font=f(92),fill=INK)
for k,(a,b) in enumerate([('生年月日','○○○○年 ○月 ○日'),('出身','○○県 ○○市'),('趣味','ゴルフ')]):
    y=470+k*62; d.text((150,y),a,font=f(32),fill=SUB); d.text((330,y),b,font=f(36),fill=INK)
photo(d,(1080,110,1770,640))
p1.save(f'{T}/p1.png')
# page 2: 二人の思い出
p2=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(p2)
d.text((150,170),'OUR STORY',font=f(34),fill=ACC)
d.line((150,222,380,222),fill=ACC,width=2)
d.text((150,265),'はじめてのドライブ',font=f(76),fill=INK)
d.text((150,375),'○○○○年 ○月　○○まで',font=f(36),fill=SUB)
photo(d,(1000,90,1380,400)); photo(d,(1420,90,1800,400))
p2.save(f'{T}/p2.png')
Image.new('RGB',(W,H),PAPER).save(f'{T}/paper.png')

G0=3.0                       # ゴルフ開始（ページ1を読む時間）
GOLF=4.475; CAR0=G0+3.6      # 白くなっている間にページ2へ切替、車スタート
SWITCH=G0+3.6; CAR=7.708; END=CAR0+CAR+1.3
fc=(f"[0]format=rgba[bg];"
    f"[1]format=rgba,fade=in:st=0.2:d=0.8:alpha=1,trim=0:{SWITCH},setpts=PTS-STARTPTS[a];"
    f"[2]format=rgba,trim=0:{END-SWITCH},setpts=PTS+{SWITCH}/TB[b];"
    f"[3]setpts=PTS+{G0}/TB[g];[4]setpts=PTS+{CAR0}/TB[c];"
    f"[bg][a]overlay=eof_action=pass[x1];[x1][b]overlay=eof_action=pass[x2];"
    f"[x2][c]overlay=eof_action=pass[x3];[x3][g]overlay=eof_action=pass,"
    f"fade=out:st={END-0.7}:d=0.7,format=yuv420p[v];"
    f"[3:a]adelay={int(G0*1000)}:all=1,apad[aud]")
out=os.path.join(HERE,'profile_sample.mp4')
subprocess.run(['ffmpeg','-y','-loglevel','error',
  '-loop','1','-framerate','24','-t',str(END),'-i',f'{T}/paper.png',
  '-loop','1','-framerate','24','-t',str(END),'-i',f'{T}/p1.png',
  '-loop','1','-framerate','24','-t',str(END),'-i',f'{T}/p2.png',
  '-i',os.path.join(PM,'golf_overlay_1080p_alpha.mov'),
  '-i',os.path.join(PM,'car_drive_alpha.mov'),
  '-filter_complex',fc,'-map','[v]','-map','[aud]','-t',str(END),
  '-c:v','libx264','-crf','18','-r','24','-c:a','aac','-b:a','192k','-movflags','+faststart',out],check=True)
print('done ->',out)
