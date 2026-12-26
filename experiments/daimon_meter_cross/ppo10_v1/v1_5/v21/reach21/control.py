"""Control distance through walk inputs. Reuse one snapshot per spacing."""
from lab import *
def run(c,r,net,neutral_net):
    ref=neutral(c,r);zone=[];out=[];evidence=[]
    # Both at rest. Manual 2P. Stand still / walk back to guard / crouch guard / jump.
    for g in range(40,181,3):
        point=approach(c,r,ref,g)
        for mode in ('idle','SG','CG','jump'):
            restore(c,r,point)
            z,tr=play(c,r,mode,1,trace=g==91)
            zone.append(dict(target=g,**z))
            if tr:
                evidence.extend(dict(reply=mode,**dict(zip('f x y hp opp d p gap dx px contact pcontact'.split(),r0))) for r0 in tr)
    write('range.csv',zone);write('range_trace.csv',evidence)
    for g in (75,90,105,120,135,150,165):
        point=approach(c,r,ref,g)
        for cmd,expected in [('5C',99),('5D',108),('236A',169),('236C',170),('63214A',141)]:
            restore(c,r,point)
            start_gap=gap(r)
            masks=input2(cmd,sign(r))
            ready=None
            for t in range(1,26):
                c.step(96,masks[t-1] if t<=len(masks) else 0)
                if now(r)[3]==expected:
                    ready=t
                    break
            assert ready,(cmd,expected,g,now(r))
            # Execute a fast 41236C from two frames before opponent's button, simultaneous motion,
            # or after seeing the first animation. Hold guard until release, preserve CPU command.
            for wait in sorted(set([0,ready-1]+[ready+dt for dt in range(0,33,4)])):
                restore(c,r,point)
                for t in range(wait):c.step(96,masks[t] if t<len(masks) else 0)
                base=save(c,r,'case')
                a,b,d,p,u,v,stop,flag=now(r)
                for mode in ('CG','jump'):
                    restore(c,r,base)
                    result,buff=play(c,r,mode,1,script=masks[wait:],length=90,trace=True)
                    entered=expected==p or wait>=ready or any(y[6]==expected for y in buff)
                    out.append(dict(target=g,initial_gap=start_gap,cmd=cmd,expected=expected,committed=int(entered),observed=ready,dt=wait-ready,at=p,own=d,
                        chip_before=104-a,blocked_before=int(26<=d<=38 and flag==32),**result))
        print('spacing',g,len(out),flush=True)
        write('controlled.csv',out)
if __name__=='__main__':eng.launch(run)
