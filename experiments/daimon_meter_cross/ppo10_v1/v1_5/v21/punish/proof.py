"""Direct FBNeo capture of two same-input prefixes and the tested 632146C branches."""
from check import *
import subprocess
from engine18 import pg, picture, FbneoClient, CONF, TemporaryDirectory, memory,native
stump='--stump' in sys.argv
mode='stump' if stump else 'punish'
def pair(c,r,logs,i,mark,t,first,last):
    rows=logs[i];base=[];new=[]
    with (B/'traces.csv').open(encoding='utf-8-sig') as f:
        code=('stump2' if i==1 else 'stump') if stump else 'T2'
        ref={int(z['f']):z for z in csv.DictReader(f) if int(z['round'])==i and z['move']==code and z['reply']=='cpu'}
        assert len(ref)==87
    for branch in (False,True):
        c.load(SRC/f'{149+i}.state')
        native(c)
        for f in range(1,last+1):
            z=rows[f]
            if f==t:
                assert rule(rows,t)
                d,p=fighters(r)
                s=1 if d.x<p.x else -1
                motion=list(command('stump','C',s,hold=2,press=4)) if code=='stump2' else seqs(s)[code]
            x=int(z['daimon_pad']) if not branch or f<t else motion[f-t] if f<t+len(motion) else 96
            c.step(x,0)
            snap=now(r)
            if not branch or f<t:assert snap==tuple(int(z[k]) for k in cols)
            elif f in ref:assert snap[:6]==tuple(int(ref[f][k]) for k in ['hp','opp','d','p','dx','px'])
            if f>=first:
                surface=picture(c.video_frame())[0].copy()
                (new if branch else base).append((surface,snap,x))
    return zip(range(first,last+1),base,new)
def main(tmp):
    pg.font.init()
    font={n:pg.font.Font('C:/Windows/Fonts/msjhbd.ttc',n) for n in [22,25,31,34]}
    white=(238,243,252);gold=(255,204,107);green=(109,245,211);muted=(170,188,204)
    screen=pg.Surface((1600,816))
    def txt(x,y,msg,col=white,n=25):
        s=font[n].render(msg,True,col)
        assert x+s.get_width()<=1600,(x,msg,s.get_width())
        screen.blit(s,(x,y))
    def keys(m):
        return ''.join(k for u,k in [(16,'↑'),(32,'↓'),(64,'←'),(128,'→'),(1,'A'),(256,'B'),(2,'C'),(512,'D')] if m&u) or '放開'
    logs=read()
    home=Path('C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll')
    writer=subprocess.Popen(['ffmpeg','-n','-nostdin','-v','error','-f','rawvideo','-s','1600x816','-pix_fmt','rgb24','-r','20','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-crf','16','-movflags','+faststart',str(B/(mode+'.mp4'))],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        with FbneoClient(home,CONF['core']['path'],CONF['rom']['path'],CONF['system_dir'],tmp,capture_video=True) as c:
            native(c);r=memory(c)
            for i,mark,t,first,last,hold,catch,damage in [(1,1785,1733,1689,1836,1768,1748,1788),(2,664,664,620,767,685,679,719)]:
                if stump:catch,damage=(1760,1794) if i==1 else (687,721)
                for f,a,b in pair(c,r,logs,i,mark,t,first,last):
                    screen.fill((11,18,28))
                    txt(25,17,f'第 {i} 局    /    神樂千鶴   '+('ACT 179 → 181' if i==1 else 'ACT 169'),white,31)
                    txt(784,19,f'F{f}   '+('原截圖' if f==mark else ''),gold,31)
                    txt(1248,24,'慢放   /   每秒 20 幀',muted)
                    for x,row,label,color in [(24,a,'原局   /   大門 v2.1',gold),(812,b,'同局分岔   /   預輸入天地返',green)]:
                        image,snap,mask=row
                        h,k,d,p,*_=snap
                        txt(x,78,label.replace('天地返','切株返') if stump else label,color)
                        txt(x+428,78,f'大門 {h:03d}    神樂 {k:03d}',white)
                        screen.blit(pg.transform.scale(image,(764,562)),(x,124))
                        txt(x,697,f'大門輸入   {keys(mask)}',color)
                        txt(x+380,697,f'大門 ACT {d}    神樂 ACT {p}',muted,22)
                    note=(f'F{t} 開始輸入  632146 + C' if f<t+15 else
                          f'F{catch} 天地返抓到，神樂最早 F{hold} 能起跳' if f<damage else
                          f'F{damage} 神樂扣 {13 if i==1 else 12} HP，大門反抓期間無傷')
                    if stump:
                        note=(f'F{t} 開始輸入  41236 + C' if f<catch else
                              f'F{catch} 切株返抓到' if f<damage else f'F{damage} 神樂扣 17 HP，大門反抓期間無傷')
                    txt(24,753,note,green,34)
                    txt(1236,761,f'原圖位置  F{mark}',gold,25)
                    frame=pg.image.tobytes(screen,'RGB')
                    writer.stdin.write(frame)
                    if f==mark:pg.image.save(screen,str(B/(f'stump{i}.png' if stump else f'compare{i}.png')))
                    if f in [mark,catch,damage]:
                        for _ in range(14):writer.stdin.write(frame)
    finally:
        writer.stdin.close()
        assert writer.wait()==0
if __name__=='__main__':
    with TemporaryDirectory() as tmp:main(tmp)
