"""Side-by-side recordings: identical corner, no defense vs immediate block."""
from record import *
from lab import bcd
def capture_branch(m,name,guard):
    fixture(m,0,0,True)
    p=BOOK[name][0]
    last=104; frames=[]; hits=[]
    for t in range(220):
        m.step(p[t] if t<len(p) else 0,160 if guard and last<104 else 0)
        _,h,x,y,d,q,bar,*_=m.sample()
        if h<last:hits.append([t+1,x,y,d,h,q,bar])
        pic=cv2.resize(gamepic(m.c),(624,437),interpolation=cv2.INTER_NEAREST)
        frames.append((pic,hits.copy()))
        last=h
    return frames
@lru_cache(maxsize=32)
def labels(index,left,right):
    p=Image.new('RGB',(1280,720),INK);d=ImageDraw.Draw(p)
    def line(x,y,t,s,c=PAPER):
        d.text((x,y),t,font=font(s,False),fill=c,anchor='lm')
    line(18,30,'神樂千鶴    /    版邊連段拆解',23,GOLD)
    line(484,30,'跳 C  →  下 A  →  弱祝詞  →  零技之礎' if not index else '跳 C  →  下 A 或下 C  →  弱祝詞  →  零技之礎',23)
    for j,ev in enumerate((left,right)):
        off=16+636*j
        title=[['京不防守    /    落地下 A','京首擊後蹲防    /    落地下 A'],
               ['京首擊後蹲防    /    落地下 A','京首擊後蹲防    /    落地下 C']][index][j]
        line(off,82,title,22,(MINT if index and j else GREY))
        for i,(t,x,y,dst,h,q,bar) in enumerate(ev):
            x0=off+11+151*i
            c=('#FF9683' if not q or q!=i+1 else MINT)
            line(x0,584,f'F{t:03}   HP {h}',16,GREY)
            line(x0,625,('被防' if not q else '重算 1' if i==2 and q==1 else f'{q} 連'),25,c)
    line(16,684,('看第 72 幀    /    不防守仍會重算連擊，按住防禦就能擋住祝詞。' if not index else
                 '同樣在第 72 幀出現祝詞    /    改成下 C，連擊數就從 2 升到 3，最後零技接成 4 連。'),22,GOLD)
    return np.asarray(p)[:,:,::-1].copy()
def main():
    with Match(True) as m:
        free=capture_branch(m,'2A_A',False)
        low=capture_branch(m,'2A_A',True)
        high=capture_branch(m,'2C_A',True)
    with (OUT/'no_guard.csv').open() as f:
        ref=next(json.loads(r['hits']) for r in csv.DictReader(f) if r['cpu']=='0' and r['wall']=='1' and r['seat']=='1')
    assert free[-1][1]==ref
    with (OUT/'links.csv').open() as f:
        refs={(r['route'],r['mode']):json.loads(r['hits']) for r in csv.DictReader(f) if r['cpu']=='0' and r['wall']=='1' and r['seat']=='1'}
    assert low[-1][1]==refs['2A_A','force'] and high[-1][1]==refs['2C_A','confirm']
    vid=encode(OUT/'JC-2A-vs-2C.mp4')
    try:
        for i,(a,b) in enumerate(((free,low),(low,high))):
            for t,((la,ea),(lb,eb)) in enumerate(zip(a,b)):
                canvas=labels(i,tuple(map(tuple,ea)),tuple(map(tuple,eb))).copy()
                canvas[109:546,12:636]=la;canvas[109:546,648:1272]=lb
                # Replay at half speed to see the point where RUSH resets.
                vid.stdin.write(canvas);vid.stdin.write(canvas)
    finally:
        vid.stdin.close();assert vid.wait()==0
if __name__=='__main__':main()
