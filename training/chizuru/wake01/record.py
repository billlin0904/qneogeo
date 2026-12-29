"""Capture the verified input branches, checking every damage and block event."""
from link import *
from panel import font,INK,GOLD,GREY,PAPER,MINT,gamepic
from challenge import encode
import numpy as np, cv2
from PIL import Image,ImageDraw
from functools import lru_cache

TAKES=[
 ('2A_A',1,'force','跳 C → 下 A → 弱祝詞 → 零技','祝詞開始被擋'),
 ('2A_direct',0,'confirm','跳 C → 下 A → 零技','下 A 直接接大絕'),
 ('2C_A',0,'confirm','跳 C → 下 C → 弱祝詞 → 零技','版中零技揮空'),
 ('2C_A',1,'confirm','跳 C → 下 C → 弱祝詞 → 零技','靠牆接到第 4 擊'),
 ('2C6A_A',1,'confirm','跳 C → 下 C → 前 A → 弱祝詞 → 零技','靠牆接到第 5 擊')]
@lru_cache(maxsize=20)
def surface(i,events,bar):
    r,wall,mode,name,title=TAKES[i]
    bad=i in (0,2)
    accent='#ff9385' if bad else MINT
    p=Image.new('RGB',(1280,720),INK)
    d=ImageDraw.Draw(p)
    def write(x,y,s,size,fill=PAPER,fixed=False):
        d.text((x,y),s,font=font(size,fixed),fill=fill,anchor='lm')
    write(20,23,'神樂千鶴   /   連段實測',21,GOLD)
    write(315,23,name,23)
    write(984,32,f'0{i+1} / 05     KOF  98',21,GOLD,True)
    write(984,95,'版邊' if wall else '版中',20,GREY)
    write(984,135,title,25,accent)
    d.line((984,174,1255,174),'#414854')
    write(984,212,'最高連擊',19,GREY);write(1135,212,'剩餘氣珠',19,GREY)
    write(985,268,str(max([e[5] for e in events] or [0])),46,GOLD,True)
    write(1136,268,str(bar),46,PAPER,True)
    d.line((984,319,1255,319),'#414854')
    write(984,354,'幀號',17,GREY);write(1077,354,'京 HP',17,GREY);write(1184,354,'判定',17,GREY)
    for j,(t,x,y,dst,h,q,stock) in enumerate(events):
        y0=396+j*41
        write(984,y0,f'F{t:03}',21,PAPER,True)
        write(1082,y0,str(h),21,PAPER,True)
        write(1184,y0,f'{q} 連' if q else '被防',19,MINT if q else '#ff9385')
    d.line((984,609,1255,609),'#414854')
    write(984,641,'京首擊後持續蹲防',19)
    write(984,682,'原版練習分岔   /   60 fps',17,GREY)
    return np.asarray(p)[:,:,::-1].copy()
def main():
    with (OUT/'links.csv').open() as f:
        refs={(r['route'],int(r['wall']),r['mode']):r for r in csv.DictReader(f) if r['cpu']=='0' and r['seat']=='1'}
    with Match(True) as m,(OUT/'video_frames.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow('frame clip local_frame pad1 pad2 hp1 hp2 act1 act2 distance rush meter freeze contact'.split())
        vid=encode(OUT/'Chizuru-JC-seal.mp4')
        try:
            for i,(route,wall,mode,name,title) in enumerate(TAKES):
                fixture(m,0,0,wall)
                def capture(m,t,k,g,hits,blocks):
                    z=m.sample();w.writerow([225*i+t,i+1,t,k,g,*z])
                    a=surface(i,tuple(map(tuple,hits)),z[6]).copy()
                    a[48:,:960]=cv2.resize(gamepic(m.c),(960,672),interpolation=cv2.INTER_NEAREST)
                    vid.stdin.write(a)
                row=run(m,route,mode,capture)
                expected=refs[route,wall,mode]
                for key in ('hits','blocks','peak','damage','spent','success'):
                    assert str(row[key])==expected[key],(i,key,row[key],expected[key])
                print(i+1,title,row['peak'],row['damage'])
        finally:
            vid.stdin.close();assert vid.wait()==0
if __name__=='__main__':main()
