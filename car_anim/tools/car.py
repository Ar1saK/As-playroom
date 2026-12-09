import numpy as np, os
from PIL import Image, ImageFilter, ImageDraw
import sys, tempfile
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S=tempfile.mkdtemp(prefix='car_')
os.symlink(os.path.join(BASE,'src'),S+'/car')
# 使い方: python3 car_anim/tools/car.py 出力.mp4
W,H=1670,940; FPS=24
frames=[Image.open(f'{S}/car/{i:02d}.png').convert('RGB').resize((W,H)) for i in range(1,13)]
last=frames[-1]; A=np.asarray(last).astype(np.uint8).copy()
hsv=np.asarray(last.convert('HSV')).astype(int)
# ---- car sprite (key out sky/grass/shadow)
x0,y0,x1,y1=130,715,410,875
h,s=hsv[...,0],hsv[...,1]
bg=(h>=36)&(h<=165)&(s>=30)
fg=(~bg)[y0:y1,x0:x1]
m=Image.fromarray(fg.astype(np.uint8)*255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
m=m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(0.7))
car=last.crop((x0,y0,x1,y1)).convert('RGBA'); car.putalpha(m)
car=car.crop(car.getbbox()); bb=Image.fromarray(fg.astype(np.uint8)).getbbox()
cx0,cy0=x0+bb[0],y0+bb[1]                     # sprite top-left in frame
cw,ch=car.size
car.save(S+'/car_sprite.png')
# ---- clean plate: fill car+shadow box from the empty strip at the left edge
g=(h>=40)&(h<=80)&(s>=40)
hor=np.argmax(g,axis=0).astype(float)
L,R=x0-25,x1+30                                   # car columns: interpolate horizon from both sides
hor[L:R]=np.linspace(hor[L-1],hor[R],R-L)
P=A.copy()
for x in range(x0-10,x1+15):
    sx=8+(x-(x0-10))%110
    dy=int(round(hor[x]-hor[sx]))
    for y in range(y0-15,min(H,y1+20)):
        yy=min(H-1,max(0,y-dy)); P[y,x]=A[yy,sx]
plate=Image.fromarray(P)
# soften seams
msk=Image.new('L',(W,H),0); ImageDraw.Draw(msk).rectangle((x0-10,y0-15,x1+14,y1+19),fill=255)
plate=Image.composite(plate.filter(ImageFilter.GaussianBlur(1.2)),plate,msk.filter(ImageFilter.GaussianBlur(3)).point(lambda v:255 if 0<v<255 else 0))
plate.save(S+'/car_plate.png')
# ---- timeline
seq=[0]*4+[k for k in range(1,10) for _ in range(3)]+[10]*3+[11]*4   # 8fps ticks; people frames 0.375s each
T_STILL=len(seq)/8; T_DRIVE=3.2; T_END=1.2
N=int(round((T_STILL+T_DRIVE+T_END)*FPS))
start=(cx0,cy0+ch)                             # bottom-left of car
end=(1430,575)                                 # near the hill top on the right
os.makedirs(S+'/carseq',exist_ok=True)
for i in range(N):
    t=i/FPS
    if t<T_STILL: fr=frames[seq[int(t*8)]]
    else:
        u=min(1,(t-T_STILL)/T_DRIVE); u=int(u*12*T_DRIVE)/(12*T_DRIVE)   # 12fps steps (stop-motion feel)
        e=u*u*(1.6-0.6*u)                        # pull away gently, then cruise
        sc=1-0.78*e
        bx=start[0]+(end[0]-start[0])*e; by=start[1]+(end[1]-start[1])*e
        by+= -1.5*abs(np.sin(e*40))*sc           # little bumps
        fr=plate.copy().convert('RGBA')
        if sc>0.05:
            w,hh=max(2,int(cw*sc)),max(2,int(ch*sc))
            sp=car.resize((w,hh),Image.LANCZOS)
            sh=Image.new('RGBA',(W,H),(0,0,0,0))
            ImageDraw.Draw(sh).ellipse((bx-0.05*w,by-0.12*hh,bx+w*1.05,by+0.05*hh),fill=(40,60,30,70))
            fr.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(1,4*sc))))
            fr.alpha_composite(sp,(int(bx),int(by-hh)))
            # car dips behind the hill crest near the end
            if e>0.85:
                a=max(0,1-(e-0.85)/0.15); fr=Image.blend(plate.convert('RGBA'),fr,a)
        fr=fr.convert('RGB')
    fr.save(f'{S}/carseq/{i:04d}.png')
print(N)

import subprocess
out=os.path.abspath(sys.argv[1]) if len(sys.argv)>1 else os.path.join(BASE,'car_drive.mp4')
subprocess.run(['ffmpeg','-y','-loglevel','error','-framerate','24','-i',S+'/carseq/%04d.png','-vf','scale=1920:1080:flags=lanczos,format=yuv420p','-c:v','libx264','-crf','18','-movflags','+faststart',out],check=True)
print('done ->',out)
