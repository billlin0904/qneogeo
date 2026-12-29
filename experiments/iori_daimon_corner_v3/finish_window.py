"""Probe neutral C buffers on landed roll frames with stick released until action."""
from cases import *
rows=ref.rows(HERE/'cases/states.csv')
with lab() as c:
    out=[]
    for r in [x for x in rows if x['set']=='a' and (x['mode']=='neutral' or (int(x['meter']) and int(x['gap'])>=74))][:8]:
        for when in range(28,37):
            c.load(HERE/'cases'/r['case'])
            d,i=fb.fighters(c.ram())
            f=64 if d.x>i.x else 128
            abstart=10 if r['mode']=='block' else 1
            a=0
            old=life(d)
            hit=move=combo=0
            press=0
            for t in range(1,72):
                pad=fb.guard(i,d) if t<abstart else 0
                if abstart<=t<abstart+4:pad=(f^192)|257
                if a and t-a==when:
                    press=t
                    gap=abs(i.x-d.x)
                    crossed=int((f==128)==(i.x<d.x))
                    pad=2
                c.step(0,pad)
                d,i=fb.fighters(c.ram())
                if i.animation in (51,57) and not a:a=t
                if i.animation>=80 and not move:move=i.animation
                if life(d)<old:
                    hit=i.animation
                    combo=c.ram()[0x82b1]
                    break
            if press:out.append(dict(case=r['case'],mode=r['mode'],when=when,gap=gap,crossed=crossed,when_hit=t,move=move,hit=hit,combo=combo))
    dump(HERE/'buffer.csv',out)
    print(Counter((r['mode'],r['when'],r['hit']) for r in out))
