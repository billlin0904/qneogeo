"""Replay both raw input streams for every first divergence. No policy invocation."""
from engine18 import *
from guard18 import contact
import engine18
from pathlib import Path
B19=Path(__file__).resolve().parent
R=B19/'results'
def affected():
    index=0
    while True:
        pending=not (R/'games.csv').exists()
        try:
            with (R/('games.part' if pending else 'games.csv')).open() as f: games=list(csv.DictReader(f))
        except FileNotFoundError:
            time.sleep(1);continue
        for z in games[index:]:
            if not z.get('new_cost'):break
            assert int(z['id'])==index
            if int(z['first']):yield z
            index+=1
        if not pending:break
        time.sleep(5)
    assert index==5100
def run(c,r,net,neutral):
    tmp=Path(engine18.tmp)/'replay.state'
    def play(z,root):
        i,side,lag,cpu,ex,f,act=[int(z[k]) for k in ('id','side','lag','cpu','ex','first','first_act')]
        db=0x8100+512*side
        setup(c,r,side,lag,cpu,ex)
        c.save(tmp);c.load(tmp)
        assert hashlib.sha256(bytes(r)).hexdigest()==z['sha']
        source=root/'runs'/f'{i:04d}.csv.gz'
        rows=gzip.decompress(source.read_bytes()).splitlines()[1:]
        hp0=hp=104;first='none';touch=cross=0;active=True
        prev=dx0=None
        for frame,line in enumerate(rows,1):
            _,pad,move,h,k,d,p,dx,px,dy,m,n,bcd,ev=line.split(b',',13)
            if frame==f:
                sha=hashlib.sha256(bytes(r)).hexdigest()
                hp0=hp
                dx0=prev
            before=r[db+0x125]
            c.step(0,int(pad)) if side else c.step(int(pad),0)
            me,other=fighters(r)[::1-2*side]
            hp,remaining=read_life(r)[::1 if side else -1]
            assert (me.animation,other.animation,me.x,other.x,hp,remaining)==tuple(map(int,(d,p,dx,px,h,k))),(i,frame)
            prev=other.x-me.x
            if frame>=f and active:
                if contact(before,r[db+0x125]):
                    flags=r[db+0xe2]&96
                    first='block' if flags==32 and 26<=me.animation<=38 else 'hurt' if flags==96 else 'other'
                    touch=frame
                    active=False
                if not cross and prev*dx0<0:cross=frame
                if other.animation!=act or frame>=f+20:active=False
            if frame==f+20:break
        return sha,[first,touch,cross,hp0-hp,frame-f+1]
    with (R/'first_impact.part').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('id cpu ex side first act state_sha v18_result v18_touch v18_cross v18_loss v18_n v19_result v19_touch v19_cross v19_loss v19_n'.split())
        for z in affected():
            s,a=play(z,B18);t,b=play(z,B19)
            assert s==t
            w.writerow([z[k] for k in ('id','cpu','ex','side','first','first_act')]+[s]+a+b)
            f.flush()
            print('replayed',z['id'],a,b,flush=True)
    (R/'first_impact.part').replace(R/'first_impact.csv')
if __name__=='__main__':launch(run)
