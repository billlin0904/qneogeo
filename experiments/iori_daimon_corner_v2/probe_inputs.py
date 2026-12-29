from fixtures import *
from corner_moves import *
def motion(cmd,f,k,rep,extra):
    b=f^192
    masks={'2':32,'6':f,'4':b,'3':32|f,'1':32|b}
    seq=[masks[a] for a in cmd for _ in range(rep)]
    return seq[:-1]+[seq[-1]]*extra+[seq[-1]|k]*5

if __name__=='__main__':
 with lab() as c:
    for j in (0,2,8):
        p=ref.read(ROOT/'fit/points.json')[j]
        for cmd,k in [('632146',2),('41236',1),('623',2),('623',1),('6',257)]:
            bins=[]
            for rep,extra in [(1,0),(1,1),(1,2),(2,1)]:
                c.load(ROOT/'fit'/p['case'])
                d,i=fb.fighters(c.ram())
                pc=cmd=='623' or k==257
                f=(guard(i,d) if not pc else guard(d,i))&192
                seq=motion(cmd,f,k,rep,extra)
                acts=[]
                for t in range(38):
                    x=seq[t] if t<len(seq) else 0
                    other=16 if cmd=='41236' and t<4 else 0
                    c.step(other,x) if pc else c.step(x,other)
                    d,i=fb.fighters(c.ram())
                    a=(i if pc else d).animation
                    if not acts or acts[-1]!=a:acts.append(a)
                bins.append(acts)
            print(p['case'],cmd,k,bins)

