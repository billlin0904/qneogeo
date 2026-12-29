"""Offline scoreboard for one continuous silent recording."""
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import numpy as np, cv2, csv
from lab import ROOT,POOL

LABELS={
 'block_low':'蹲防','block_high':'站防','walk':'前進','dash':'前衝',
 'poke':'站 C','kick':'站 D','jump_c':'前跳 C','sweep':'下 D',
 'dp':'天神之理','reflect':'玉響之瑟音','clone':'神速之祝詞',
 'quick':'下 C 接玉響','low_dp':'下段接天神','mid_clone':'下 C 接分身',
 'kick_clone':'近 D 接分身','wall_clone':'版邊接天瑞','low_seal':'下段接零技',
 'seal':'下 C 接零技','wall_seal':'版邊分身接零技','formation':'三籟之布陣'}
GOLD='#F5CE76'
INK='#101217'
PAPER='#F6F3E9'
GREY='#ABB1BC'
MINT='#74DEC0'
with (POOL.parent/'roster.csv').open(encoding='utf-8-sig') as f:
    roster=[r[1] for r in list(csv.reader(f))[1:]]
def enemy(n):
    return roster[n] if 0<=n<len(roster) else '選角中'

def gamepic(client):
    v=client.video_frame()
    a=np.frombuffer(v.data,np.uint8).reshape(v.height,v.pitch)[:,:v.width*2].reshape(v.height,v.width,2)
    return cv2.cvtColor(a,cv2.COLOR_BGR5652BGR)
@lru_cache(maxsize=20)
def font(size,mono):
    return ImageFont.truetype('C:/Windows/Fonts/'+('consolab.ttf' if mono else 'msjhbd.ttc'),size)

@lru_cache(maxsize=24)
def header(stage,cpu,points):
    p=Image.new('RGB',(960,48),INK)
    d=ImageDraw.Draw(p)
    d.text((20,23),'神樂千鶴   /   AI      ×      '+enemy(cpu),font=font(22,False),fill=PAPER,anchor='lm')
    msg='家用單人模式   /   兩勝制' if not stage else f'第 {stage} 關     /     兩勝制     {points[0]} : {points[1]}'
    d.text((939,23),msg,font=font(21,False),fill=GOLD,anchor='rm')
    return np.asarray(p)[:,:,::-1]

@lru_cache(maxsize=48)
def board(hp,life,stock,action,choices,combo,peak,supers,status,wins,losses):
    p=Image.new('RGB',(320,720),INK)
    d=ImageDraw.Draw(p)
    def tx(x,y,s,size=18,c=PAPER,mono=False,align='lm'):
        d.text((x,y),s,font=font(size,mono),fill=c,anchor=align)
    def bar(x,y,width,f,color):
        d.rectangle((x,y,x+width,y+6),fill='#323642')
        if f>0:d.rectangle((x,y,x+int(width*min(1,f)),y+6),fill=color)
    d.line((0,0,0,720),'#514641')
    d.rectangle((22,19,26,39),fill=GOLD)
    tx(36,30,'CHIZURU    /    v0.1',20,GOLD,True)
    tx(22,73,'LEVEL 8',32,PAPER,True)
    tx(294,73,'SINGLE',18,GREY,True,'rm')
    d.line((22,104,296,104),'#343844')
    for x,title,n,color in [(22,'神樂',hp,GOLD),(173,'對手',life,MINT)]:
        tx(x,131,title+'  HP',17,GREY)
        tx(x,172,f'{n:03d}' if n>=0 else '---',41,color if n>22 or n<0 else '#FF8479',True)
        bar(x,199,122,n/104,color)
    tx(22,238,'氣珠',18,GREY)
    tx(86,238,str(stock) if hp>=0 else '–',23,GOLD)
    tx(173,238,'大絕發動',17,GREY)
    tx(294,238,str(supers),23,GOLD,True,'rm')
    d.line((22,266,296,266),'#343844')
    tx(22,294,'PPO   /   本次選招',18,GOLD)
    tx(22,336,LABELS.get(action,action),26)
    tx(22,380,'選招機率前三名',16,GREY)
    for i,(n,percent) in enumerate(choices):
        y=413+i*45
        col=GOLD if n==action else PAPER
        tx(22,y,LABELS[n],17,col)
        tx(296,y,f'{percent:.1f}%',18,col,True,'rm')
        bar(22,y+14,273,percent/100,col)
    d.line((22,540,296,540),'#343844')
    tx(22,573,'連擊',19,GREY)
    tx(81,573,str(combo),26,GOLD,True)
    tx(173,573,'最高',19,GREY)
    tx(294,573,str(peak),26,GOLD,True,'rm')
    tx(22,617,'回合戰績',18,GREY)
    tx(294,617,f'{wins} 勝  {losses} 敗',19,PAPER,False,'rm')
    d.rectangle((22,659,296,701),fill='#24252B')
    tx(159,679,status,18,GOLD,False,'mm')
    return np.asarray(p)[:,:,::-1]

def render(client,stage,cpu,points,*details):
    view=np.empty((720,1280,3),np.uint8)
    view[:48,:960]=header(stage,cpu,tuple(points))
    view[48:,:960]=cv2.resize(gamepic(client),(960,672),interpolation=cv2.INTER_NEAREST)
    view[:,960:]=board(*details)
    return view

@lru_cache(maxsize=8)
def drill_text(name):
    from options import ROUTES
    img=Image.new('RGB',(1280,48),INK)
    d=ImageDraw.Draw(img)
    d.text((20,24),'練習驗證   /   神樂千鶴   ×   大門',font=font(21,False),fill=PAPER,anchor='lm')
    d.text((931,24),ROUTES[name]['commands'].replace(' ',' > '),font=font(21,True),fill=GOLD,anchor='rm')
    d.text((982,24),'命中確認   /   對手挨打後蹲防',font=font(18,False),fill=MINT,anchor='lm')
    return np.asarray(img)[:,:,::-1]

def drill_overlay(img,name):
    img[:48]=drill_text(name)
    for x,y,w,h,text in [(975,49,290,45,'大絕連段測試'),(975,270,300,45,'指定練習路線'),
                          (975,362,295,55,'測試時預設一顆氣'),(975,592,300,52,'未計入正式挑戰')]:
        img[y:y+h,x:x+w]=patch(w,h,text)

@lru_cache(maxsize=8)
def patch(w,h,text):
    p=Image.new('RGB',(w,h),INK)
    ImageDraw.Draw(p).text((7,h//2),text,font=font(19,False),fill=GREY,anchor='lm')
    return np.asarray(p)[:,:,::-1]
