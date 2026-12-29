"""Record selected dummy branches and cross-check the damage log. No new CPU game."""
from routes import *
from lab import Match
from panel import gamepic,font,INK,GOLD,PAPER,MINT,GREY
from challenge import encode
from PIL import Image,ImageDraw
import csv,json,cv2,numpy as np,functools

TAKES=[
 ('center','lights_236','輕攻擊接玉響'),
 ('center','lights_dp','輕攻擊接天神'),
 ('center','lights_seal','輕攻擊接零技'),
 ('center','close_seal','近 C 直接接零技'),
 ('center','jc_quick','小跳 C 接玉響'),
 ('center','jc_low_half','小跳 C 接神速之祝詞'),
 ('center','jc_seal','小跳 C 接零技'),
 ('center','jc_formation_d','版中強三籟'),
 ('corner','jc_formation_b','版邊弱三籟'),
 ('corner','jc_formation_d','版邊強三籟')]
@functools.lru_cache(maxsize=48)
def score(i,peak,hurt,stock):
    stage,name,title=TAKES[i]
    first,end,air=ROUTES[name]
    starter='2B > 2A > 2A' if first=='2B' else ('j.C > ' if air else '')+first
    cmd=starter+' > '+end+('~D' if end=='63214D' else '')
    p=Image.new('RGB',(1280,720),INK)
    d=ImageDraw.Draw(p)
    def text(x,y,s,size,c=PAPER,fixed=False):
        d.text((x,y),s,font=font(size,fixed),fill=c,anchor='lm')
    text(19,24,'神樂千鶴   /   原版連段測試',20,GOLD)
    text(425,24,cmd,23,PAPER,True)
    text(985,38,f'{i+1:02d} / 10     KOF 98',20,GOLD,True)
    text(985,99,title,24)
    text(985,151,'對手   /   大門五郎',18,GREY)
    text(985,188,'版中' if stage=='center' else '對手靠牆',19,MINT)
    d.line((985,221,1255,221),'#454854')
    for j,(k,n) in enumerate([('最高連擊',peak),('累計扣血（含削血）',hurt),('神樂剩餘氣珠',stock)]):
        text(985,258+j*110,k,18,GREY)
        text(985,305+j*110,str(n),42,GOLD if j==0 else PAPER,True)
    d.line((985,578,1255,578),'#454854')
    text(985,617,'首擊後立即蹲防',20)
    text(985,662,'練習模式   /   固定指令',18,GREY)
    return np.asarray(p)[:,:,::-1].copy()

def main(base):
    with (base/'roster/trials.csv').open() as f:
        ref={(r['stage'],r['route']):r for r in csv.DictReader(f)
             if r['cpu']=='2' and r['seat']=='1' and r['mode']=='hit_guard'}
    timeline=[]
    with Match(True) as m:
        vid=encode(base/'Chizuru-combos-v02.mp4')
        f=0
        try:
            for i,(stage,name,title) in enumerate(TAKES):
                exp=ref[stage,name]
                m.dummy(2,0,gap=31,lag=151)
                if stage=='corner':
                    for _ in range(270):m.step(128,128)
                    for _ in range(25):m.step(0)
                if ROUTES[name][2]:
                    for j in range(25):m.step(64)
                    for j in range(18):m.step(0)
                m.r[m.me+0x1e2]=int(exp['meter_before'])
                action=Confirm(m,name);start=f+1;peak=0;prev=104;events=[]
                for t in range(270 if 'formation' in name else 168):
                    k=action.send(m)
                    m.step(k,0 if prev==104 else 160 if m.face() else 96)
                    h,p,x,y,gap,q,bar,*_=m.sample()
                    if p<prev:events.append([t+1,x,prev-p,q,gap])
                    prev=p
                    peak=max(q,peak)
                    view=score(i,peak,104-p,bar).copy()
                    view[48:,:960]=cv2.resize(gamepic(m.c),(960,672),interpolation=cv2.INTER_NEAREST)
                    vid.stdin.write(view)
                    f+=1
                assert events==json.loads(exp['events']),(name,events,exp)
                timeline.append(dict(frame=start,seconds=round((start-1)/60,2),title=title,
                    stage=stage,route=name,valid=int(exp['pass_test']),damage=104-p,combo=peak))
        finally:
            vid.stdin.close();assert vid.wait()==0
    (base/'clips.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf8')
    print('verified',len(timeline),'clips',f,'frames')
if __name__=='__main__':main(ROOT/'runs/v02')
