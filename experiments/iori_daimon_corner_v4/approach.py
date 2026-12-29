"""Offline check of the ACT129 spacing and whether front A really hits."""
from probe import *
from escapes import CloseCRekka
def run():
    tape=ref.rows(V3/'adaptive2/r04/frames.csv')
    with lab() as c, tempfile.TemporaryDirectory() as tmp:
        c.load(BASE/'show10/183.state')
        for r in tape[:1278]:c.step(int(r['daimon_pad']),int(r['iori_pad']))
        p=Path(tmp)/'at_exit.state'
        c.save(p)
        records=[]
        for limit in (58,50,46,43,40,38,36,34,32):
            c.load(p)
            d,i=fb.fighters(c.ram())
            h,o=life(i),life(d)
            assert (h,o)==(104,66)
            press=0
            chain=CloseCRekka()
            hits=[]
            for t,z in enumerate(tape[1278:1278+160],1):
                if not press and abs(d.x-i.x)>limit and d.animation==129:
                    key=128 if i.x<d.x else 64
                elif not press:
                    press=t
                    gap=abs(d.x-i.x)
                    key=2
                elif not chain.hits and t-press<=13:key=0
                else:
                    key=chain.pad(t,i,d,False)
                    if key is None:key=defense(d,i)
                prev=i,d
                c.step(int(z['daimon_pad']),key)
                ram=c.ram()
                d,i=fb.fighters(ram)
                if press:chain.observe(t,press,'standC',prev,(i,d),{0x84b1:ram[0x82b1]})
                if life(prev[1])>life(d):hits.append((t+1278,i.animation,ram[0x82b1]))
            print(limit,press,gap,o-life(d),h-life(i),hits)
            records.append(dict(limit=limit,press=press,gap=gap,dealt=o-life(d),taken=h-life(i),hits=str(hits)))
        dump(OUT/'approach.csv',records)
if __name__=='__main__':run()
