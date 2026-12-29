"""Extra checks for the setup, the DP bait follow-up and the common defense control."""
from oki import *
def save(rows,name):
    with (OUT/name).open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    openers=[];punishes=[];free=[]
    with Match() as m:
        for cpu in [0,27,2]:
            for side in range(2):
                for wall in (0,1):
                    fixture(m,cpu,side,wall,0)
                    start=m.dir/'base.state';m.c.save(start)
                    for k in ('2D','3B','6C','6D'):
                        m.c.load(start)
                        seq=[]
                        for t in range(150):
                            z=mask(k[0]) if t<2 else mask(k) if t<8 else 0
                            m.step(flip(z) if side else z)
                            a,b,x,y,d,*_=m.sample()
                            if not seq or seq[-1][1:4]!=[x,y,b]:seq.append([t+1,x,y,b,d])
                        openers.append(dict(cpu=cpu,seat=side+1,wall=wall,cmd=k,damage=104-b,
                                            wake=int(any(v[2]==72 for v in seq)),events=json.dumps(seq)))
                    if cpu!=2:
                        m.c.load(start)
                        s,w,h0=baseline(m)
                        for dp in ('dpA','dpC'):
                            for at in ([49,54,58,63,68,72] if cpu==0 else [60,65,70,75,80,85]):
                                p,g=inputs('bait',w)
                                p[w+36:]=[128]*(at-36)+[0]*154
                                put(p,w+at,'C',4);put(p,w+at+10,'6A')
                                row=trial(m,s,w,h0,'bait',dp,p,g,w)
                                row['wall']=wall;row['button_after_wake']=at;punishes.append(row)
                    fixture(m,cpu,side,wall)
                    acts=[];last=104
                    for t,z in enumerate(BOOK['2A_A'][0]):
                        m.step(flip(z) if side else z)
                        _,h,x,y,d,q,b,*_=m.sample()
                        if h<last:acts.append([t+1,x,y,d,h,q,b])
                        last=h
                    free.append(dict(cpu=cpu,seat=side+1,wall=wall,hits=json.dumps(acts)))
    save(openers,'openers.csv');save(punishes,'punishes.csv');save(free,'no_guard.csv')
    print(len(openers),len(punishes),len(free))
if __name__=='__main__':main()
