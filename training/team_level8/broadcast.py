"""Uncut AES Team Play capture and player-specific HUD."""
import csv, json, shutil, tempfile
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
import cv2
from single_live import Display,pg,panel,History
from rate_strip import plot
from turning_points import MOVES
from team import ORDER,ROLE,NAME,KEYS,INTRO,SEED,ready,save,menu,digest,HOME,MODEL
from height_guard import TABLE as HEIGHT_TABLE
from lab import ROOT

GOLD,WHITE,SOFT,MINT,RED='#ffd67a','#f4f3ed','#aeb5c2','#71e2c8','#ff796f'
NAMES={27:'八神',2:'大門',15:'神樂'}
VERS={27:'Stage 3  /  Guard+',2:'v2.1  /  PPO',15:'v0.3+G  /  PPO'}
TAGS=dict(BALANCED='均勢',SAFE='穩健',AGGRESSIVE='進攻',stand_guard='站防',low_guard='蹲防',
          tenchi='天地返',head='頭上揮擊',stun='受創硬直',ppo_head='頭上揮擊',ppo_2a='下 A',
          ppo_far_d='遠站 D',ppo_jump_d='前跳 D',storm='嵐之山',v20_6AB='前 AB',v20_214D='重超受身')

def opponent_count(cpu,team_id):
    # Only the final solo fight ends the run. A single Shingo victory still
    # needs the same order-select confirmation as a full team victory.
    return 1 if (team_id,cpu) in ((12,37),(13,36)) else 3

def draw(d,x,y,s,size=17,color=WHITE,anchor='lm',mono=False):
    d.text((x,y),s,font=panel.font(size,mono),fill=color,anchor=anchor)

@lru_cache(maxsize=50)
def caption(stage,who,cpu,won,lost):
    img=Image.new('RGB',(960,48),'#0d1015')
    d=ImageDraw.Draw(img)
    draw(d,18,24,'KOF 98   /   TEAM PLAY',20,GOLD,mono=True)
    title=NAME[who]+'     vs     '+panel.enemy(cpu) if stage else '八神庵　大門五郎　神樂千鶴'
    draw(d,480,24,title,22,WHITE,'mm')
    draw(d,940,24,f'第 {stage} 關      {won} : {lost}' if stage else 'LEVEL 8',20,GOLD,'rm')
    return np.array(img)[:,:,::-1]

class HUD:
    def __init__(self):
        self.t=History()
        self.last=None
    def image(self,m,F,stage,who,cpu,won,lost,status,rf,h,q,act,label,combo,stock,active,round_id):
        img=np.empty((720,1280,3),np.uint8)
        img[:48,:960]=caption(stage,who,cpu,won,lost)
        img[48:,:960]=cv2.resize(panel.gamepic(m.c),(960,672),interpolation=cv2.INTER_NEAREST)
        sig=(F//6,stage,who,cpu,h,q,status,act,label,combo,stock)
        if sig!=self.last:
            self.last=sig
            p=Image.new('RGB',(320,720),'#101318')
            d=ImageDraw.Draw(p)
            draw(d,20,27,'TEAM AI   /   LEVEL 8',21,GOLD,mono=True)
            draw(d,20,64,'單挑預估勝率　·　依血差',16,SOFT)
            val=self.t.value
            draw(d,20,107,f'{val:.0%}' if val is not None else '—',41,RED if val is not None and val<.5 else GOLD,mono=True)
            if self.t.change[0]>=10:draw(d,298,108,f'↓ {self.t.change[0]:.1f} pp',18,RED,'rm')
            plot(p,(20,142,280,90),self.t.frames,self.t.f,False)
            for x,n,hp,c in [(20,NAMES.get(who,'我方'),h,GOLD),(168,'對手',q,MINT)]:
                draw(d,x,257,n,16,c)
                draw(d,x+128,257,str(hp) if hp>=0 else '—',22,c,'rm',True)
                d.rectangle((x,277,x+128,281),'#363c47')
                if hp>0:d.rectangle((x,277,x+round(hp/104*128),281),c)
            draw(d,20,307,f'持氣   {stock} 顆',17)
            draw(d,298,307,f'連擊   {combo}',17,MINT,'rm')
            d.line((20,334,300,334),'#373e47')
            draw(d,20,363,'我方出場順序',17,GOLD)
            draw(d,298,363,f'剩餘  {3-lost}  /  {max(0,getattr(self,"targets",3)-won)}',16,SOFT,'rm')
            for i,n in enumerate(ORDER):
                y=404+42*i
                present=who==n and active
                if present:d.rectangle((13,y-18,306,y+18),'#3a3221')
                color=SOFT if i<lost else GOLD if present else WHITE
                draw(d,23,y,f'{i+1}   {NAME[n]}',18,color)
                draw(d,296,y,'退場' if i<lost else '出戰中' if present else '待命',16,color,'rm')
            d.line((20,519,300,519),'#373e47')
            draw(d,20,548,VERS.get(who,'TEAM PLAY'),17,GOLD,mono=True)
            if who in NAME and act!='':
                move=MOVES.get(NAMES[who],{}).get(act,'ACT '+str(act))
                draw(d,20,588,move,23)
                s=panel.LABELS.get(label,label) if who==15 else TAGS.get(label,label)
                draw(d,20,625,s[:20],16,MINT)
            else:draw(d,20,594,'原生團體戰　3 vs 3',20)
            draw(d,20,666,status,17,WHITE)
            draw(d,20,698,f'REC    F{F:06}    R{round_id:02}   +{rf}',17,GOLD,mono=True)
            self.right=np.asarray(p)[:,:,::-1]
        img[:,960:]=self.right
        return img


def run_game(dest,m,team,audio):
    meta=dict(mode='AES TEAM PLAY',order=ORDER,menu=KEYS,level=8,intro=INTRO,seed=SEED,
        version=VERS,settings='original life carry, stop at team loss or final victory',fps=audio.fps,rate=audio.rate,
        hashes={str(path.relative_to(HOME.parents[1])):digest(path) for path in
                [HOME/'team.py',HOME/'controller.py',HOME/'broadcast.py',HOME/'after_guard.py',HOME/'iori_defense.py',
                 HOME/'height_guard.py',HEIGHT_TABLE,MODEL/'model/chizuru_ppo.pt',
                 ROOT/'v03/cover_tables.json',ROOT/'v03/cover_driver.py',ROOT/'v03/single_live.py',ROOT/'v03/punish.py']})
    meta['after_guard']='shared-v2.1'
    meta['height_guard']='team-overhead-v1'
    (dest/'source').mkdir()
    for filename in HOME.glob('*.py'):
        shutil.copyfile(filename,dest/'source'/filename.name)
    save(dest/'manifest.json',meta)
    with tempfile.TemporaryDirectory(prefix='aes-team-',ignore_cleanup_errors=True) as space:
        tmp=Path(space)
        screen=Display(tmp,audio,'TEAM')
        pg.display.set_caption("KOF '98    /    TEAM PLAY     IORI + DAIMON + CHIZURU    /    LEVEL 8     REC")
        try:
            with (dest/'frames.csv').open('x',newline='',encoding='utf8') as log:
                match(dest,m,team,screen,log)
        finally:
            try:
                screen.close()
                src=tmp/'Chizuru-TEAM-Level8.mp4'
                if src.is_file():
                    with src.open('rb') as f,(dest/'Iori-Daimon-Chizuru-Level8.mp4').open('xb') as out:
                        shutil.copyfileobj(f,out,1024*1024)
                    print('MOVIE',dest,src.stat().st_size,flush=True)
            finally:
                pg.quit()


def match(dest,m,team,screen,log,delay=0):
    hud=HUD()
    frames=csv.writer(log)
    frames.writerow('frame stage round round_frame who cpu p1 p2 hp opp_hp my_act opp_act gap meter combo action score_1 score_2 clock_bcd'.split())
    F=stage=won=lost=rf=round_id=last_end=first=0
    new=True
    active=False
    after=None
    who=cpu=h=q=-1
    combo=stock=0
    tag=x=y=gap=''
    status='選單與選角'
    r=m.r
    result=[]
    keys=[0]*delay+menu(KEYS)
    marks={len(menu(KEYS[:16])):'expert',len(menu(KEYS[:22])):'team',1910:'lineup',2040:'order'}
    while after is None or after>0:
        if screen is not None and any(e.type==pg.QUIT or (e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE) for e in pg.event.get()):
            print('VIEWER STOP',flush=True)
            return
        if after is None and not active and F>len(keys)+180 and F-last_end>155 and ready(m):
            who,cpu=r[0x8170],r[0x8370]
            if new:
                stage+=1
                won=lost=0
                new=False
            if lost>=3 or ORDER[lost]!=who:
                raise RuntimeError(('unexpected order',stage,won,lost,who))
            boss=(cpu==36 and r[0xa85d]==13)
            opponent_team=int(r[0xa85d])
            hud.targets=opponent_count(cpu,opponent_team)
            round_id+=1
            team.enter(m,round_id)
            rf=0
            first=F+1
            active=True
            hud.t.reset()
            status='團體戰進行中'
            start_hp=m.sample()[:2]
            print('START',stage,round_id,who,cpu,start_hp,F,'boss',boss,flush=True)
        if screen is not None:screen.audio.pcm.clear()
        if (playing:=active):
            k,tag=team.step(m)
            rf+=1
            h,q,x,y,gap,combo,stock,*_=m.sample()
            done=not min(h,q) or r[0xa83b]==r[0xa83a]==0
            hud.t.update(rf,h,q,done)
            if done:
                won+=int(h>=q)
                lost+=int(h<=q)
                new=won>=hud.targets
                fail=lost>=3
                entry=dict(stage=stage,round=round_id,first=first,end=F+1,frames=rf,who=who,cpu=cpu,enemy=panel.enemy(cpu),
                           start_hp=start_hp,hp=h,enemy_hp=q,points=[won,lost],boss=boss,opponent_team=opponent_team,
                           targets=hud.targets,outcome='W' if h>q else 'L' if h<q else 'D')
                result.append(entry)
                save(dest/'results.json',result)
                print('END',stage,round_id,who,cpu,h,q,won,lost,F+1,flush=True)
                last_end=F+1
                active=False
                if fail or (new and boss):
                    status='隊伍落敗，不續關' if fail else '全關通過'
                    after=320 if fail else 530
                elif new:status='過關　等待下一隊'
                else:status='回合結束　換人準備'
        else:
            k=keys[F] if F<len(keys) else 0
            if after is not None:
                after-=1
            elif new and stage and F-last_end>330 and r[0xa83b]!=96:
                # Reconfirm the original order in the next ORDER SELECT.
                k=1 if (F-last_end)%40<4 else 0
            m.step(k)
            if F-last_end>13000:
                raise RuntimeError('No playable round after transition')
        F+=1
        frames.writerow([F,stage,round_id,rf if playing else 0,who,cpu,k,0,h,q,x,y,gap,stock,combo,tag if playing else '',won,lost,r[0xa83b]])
        if screen is not None:
            img=hud.image(m,F,stage,who,cpu,won,lost,status,rf,h,q,x,tag,combo,stock,active,round_id)
            screen.present(img)
            if F in marks or playing and (rf==80 or not active):
                cv2.imwrite(str(dest/(marks.get(F,f'f{F:06}')+'.png')),img)
        if F%120==0:log.flush()
    if screen is not None:cv2.imwrite(str(dest/'last.png'),img)
    print('STOP',F,stage,won,lost,flush=True)
    return result
