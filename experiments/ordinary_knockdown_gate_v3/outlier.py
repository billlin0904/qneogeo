"""Pair the outlier with direct cancellation without changing a Gate input."""
from common import *
from unittest.mock import patch
def main():
    x=next(e for e in panel('check') if e['hit_ram'].startswith('75e47f611d'))
    setup()
    import spacing
    try:
        rows=[]
        for name,cls in [('spaced',spacing.SpacedRekka),('direct',spacing.DirectRekka)]:
            age=-57
            orig=v.step
            def step(s,pa,pb):
                nonlocal age
                (a,b),ram=orig(s,pa,pb)
                age+=1
                if 45<=age<=175:
                    rows.append(dict(version=name,age=age,ioripad=pa,kyopad=pb,iori=a.animation,kyo=b.animation,x1=a.x,x2=b.x,y1=a.y,y2=b.y,
                        distance=abs(a.x-b.x),hp_iori=r.hp(a,ram,s),hp_kyo=r.hp(b,ram,1-s),rush=ram[0x84b1-512*s]))
                return (a,b),ram
            with patch.object(spacing,'SpacedRekka',cls),patch.object(v,'step',step):
                z=get_module('ab').branch(x,'ab_dash','back_roll')
                assert z['rise']==57
                print(name,z['rush'],z['reason'],z['hp'],[(k, min(e['age'] for e in rows if e['version']==name and e['iori']==k)) for k in (98,179,142,146,150) if any(e['version']==name and e['iori']==k for e in rows)])
        put(ROOT/'calibration_outlier.csv',rows)
    finally:r.c.close()
if __name__=='__main__':main()
