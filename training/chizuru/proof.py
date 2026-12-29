"""Record controlled hit-confirm drills separately from the single official run."""
from challenge import *
from options import ROUTES
from panel import LABELS
from verify import EXPECTED

def proof(base):
    verified=catalogue(base/'check')
    dest=base/'drills'
    with Match(True) as m:
        dest.mkdir(exist_ok=False)
        vid=encode(dest/'Chizuru-Super-Drills.mp4')
        clips=[]
        frame=0
        try:
            for name in ('low_seal','seal','wall_seal','formation'):
                assert 2 in verified[name]
                m.dummy(2,0,stock=1,lag=147)
                if name=='wall_seal':
                    for _ in range(270):m.step(128,128)
                    for _ in range(25):m.step(0)
                first=frame+1
                op=Option(m,name)
                hits=[];peak=0;last=104;cast=0
                for t in range(342 if name=='formation' else 203):
                    other=0 if not hits else 160 if m.face() else 96
                    k=op.next(m)
                    m.step(k or 0,other)
                    h,p,x,y,d,q,stock,*_=m.sample()
                    if x in (176,187):cast=1
                    if p<last:hits.append((frame+1,x,last-p,q))
                    last=p
                    peak=max(peak,q)
                    img=render(m.c,0,2,[0,0],h,p,stock,name,(),q,peak,cast,'練習驗證',0,0)
                    from panel import drill_overlay
                    drill_overlay(img,name)
                    vid.stdin.write(img)
                    frame+=1
                assert cast and not op.cancelled
                assert [j[-1] for j in hits]==list(range(1,len(hits)+1))
                assert [j[1] for j in hits if j[2]>1]==EXPECTED[name],hits
                clips.append(dict(option=name,frames=[first,frame],combo=peak,damage=104-last,hits=hits))
                print(name,peak,104-last)
        finally:
            vid.stdin.close();assert vid.wait()==0
        (dest/'events.json').write_text(json.dumps(clips,indent=2))
if __name__=='__main__':proof(Path(sys.argv[1]))
