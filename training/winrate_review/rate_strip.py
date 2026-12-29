"""HUD for the replayable video feed. No model or input access."""
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fight_review import Peaks, DROP, display, estimate

BG='#101217'
GOLD='#FFD579'
TEAL='#72E1C9'
RED='#FF726B'
SOFT='#C0C5CC'
WHITE='#FAF7F0'


@lru_cache(maxsize=18)
def font(size,mono):
    return ImageFont.truetype('C:/Windows/Fonts/'+('consolab.ttf' if mono else 'msjhbd.ttc'),size)


def text(d,x,y,val,size=16,color=WHITE,anchor='lm',mono=False):
    d.text((x,y),val,font=font(size,mono),fill=color,anchor=anchor)


@lru_cache(maxsize=12)
def gradient(w,h,color):
    start=np.array([16,18,23])
    rgb=np.frombuffer(bytes.fromhex(color[1:]),dtype=np.uint8)
    ramp=np.linspace(.52,.055,h)[:,None]
    pixels=np.broadcast_to((start+(rgb-start)*ramp)[:,None,:],(h,w,3))
    return Image.fromarray(pixels.astype('uint8'))


def plot(im, region, history, end, dual):
    x,y,w,h=region
    chart=Image.new('RGB',(w,h),BG)
    draw=ImageDraw.Draw(chart)
    last=max(240,end)
    right=w-5
    def row(p):
        return 4+round((1-p)*(h-9))
    def path(invert):
        xy=[]
        for f,p in history:
            pos=4+round((right-4)*f/last)
            if xy:
                xy.append((pos,xy[-1][1]))
            xy.append((pos,row(1-p if invert else p)))
        xy.append((4+round((right-4)*end/last),xy[-1][1]))
        return xy
    if history:
        line=path(False)
        tone=GOLD if dual or history[-1][1]>=.5 else RED
        mask=Image.new('L',(w,h),0)
        ImageDraw.Draw(mask).polygon(line+[(line[-1][0],h),(4,h)],fill=255)
        chart.paste(gradient(w,h,tone),mask=mask)
    mid=row(.5)
    for a in range(5,w-5,9):
        draw.line((a,mid,a+4,mid),'#8F9099')
    draw.rectangle((0,0,w-1,h-1),outline='#474544')
    if history:
        if dual:
            other=path(True)
            draw.line(other,fill=TEAL,width=2)
            draw.ellipse((other[-1][0]-3,other[-1][1]-3,other[-1][0]+3,other[-1][1]+3),fill=TEAL)
        draw.line(line,fill=tone,width=2)
        a,b=line[-1]
        draw.ellipse((a-3,b-3,a+3,b+3),fill=tone)
    im.paste(chart,(x,y))


class History:
    def __init__(self):
        self.reset()

    def reset(self):
        self.frames=[]
        self.f=0
        self.raw=self.value=None
        self.tracks=[Peaks(),Peaks()]
        self.change=[0.,0.]
        self.key=self.buffer=None

    def update(self,f,hp,foe,done=False):
        if f<=self.f:
            self.reset()
        self.f=f
        self.raw=estimate(hp,foe)
        self.value=display(self.raw,hp,foe,done)
        if not self.frames:
            self.frames.append((0,.5))
        if self.frames[-1][1]!=self.value:
            self.frames.append((f,self.value))
        self.change=[p.push(f,v)[1] for p,v in zip(self.tracks,(self.raw,1-self.raw))]

    def render(self,dual,hp=-1,foe=-1,stock=0,casts=0,wins=0,losses=0,gap=0,game=0):
        # Repaint immediately on a state change. Otherwise the moving time axis is 10 Hz.
        key=(dual,self.f//6,len(self.frames),self.value,hp,foe,stock,casts,wins,losses,gap,game,*self.change)
        if self.key==key:
            return self.buffer
        im=Image.new('RGB',(366,197) if dual else (320,216),BG)
        d=ImageDraw.Draw(im)
        p=self.value
        s=f'{p:.0%}' if p is not None else '—'
        score=f'{wins/(wins+losses):.0%}' if wins+losses else '—'
        if dual:
            for x,who,tone,rate in [(21,'大門',GOLD,p),(345,'八神',TEAL,1-p)]:
                anchor='lm' if who=='大門' else 'rm'
                text(d,x,19,who+' 勝率',16,tone,anchor)
                text(d,x,52,f'{rate:.0%}',36,RED if rate<.5 else tone,anchor,True)
            text(d,183,19,'本局估計',14,SOFT,'mm')
            text(d,183,49,'50%  基準線',14,SOFT,'mm')
            plot(im,(21,77,324,66),self.frames,self.f,True)
            text(d,21,162,f'大門系列勝率  {score}',15)
            text(d,345,162,f'{wins} 勝  {losses} 敗',15,WHITE,'rm')
            index=int(self.change[1]>self.change[0])
            amount=self.change[index]
            text(d,21,184,f'R{game:02d}    距離 {gap}',14,SOFT)
            text(d,345,184,('八神' if index else '大門')+f'  ↓{amount:.1f} pp' if amount>=DROP else '血差估計',
                 15,RED if amount>=DROP else SOFT,'rm')
        else:
            text(d,22,15,'神樂・本局預估勝率',16,WHITE)
            text(d,298,15,'系列勝率',15,SOFT,'rm')
            text(d,21,48,s,38,RED if p is not None and p<.5 else GOLD,'lm',True)
            text(d,298,47,score,25,WHITE,'rm',True)
            if self.change[0]>=DROP:
                text(d,112,47,f'↓ {self.change[0]:.1f} pp',15,RED)
            plot(im,(22,73,276,65),self.frames,self.f,False)
            for x,label,n,ink in [(22,'神樂',hp,GOLD),(172,'對手',foe,TEAL)]:
                text(d,x,159,label+' HP',15,SOFT)
                text(d,x+125,159,f'{n:03}' if n>=0 else '---',23,RED if 0<=n<=22 else ink,'rm',True)
                d.rectangle((x,176,x+125,180),fill='#323642')
                if n>0:
                    d.rectangle((x,176,x+round(125*n/104),180),fill=ink)
            text(d,22,199,f'氣珠   {stock}',16,WHITE)
            text(d,170,199,f'大絕發動   {casts}',16,WHITE)
        self.buffer=np.asarray(im)
        self.key=key
        return self.buffer
