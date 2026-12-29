"""Paired timing probes against a scripted jump. Input times in output use F1."""
import csv, json, subprocess, sys, concurrent.futures
from pathlib import Path
from test import ROOT, fixture, Match, run
OUT = ROOT / 'runs/norito_delay01'

def collect(back,side):
    with Match() as m, (OUT/f'kyo-{back}-{side}.csv').open('x',newline='') as f:
        fixture(m,0,side,1,back)
        m.c.save(m.dir/'branch.state')
        writer=None
        for direction in ('7','8'):
            for start in range(6,27,2):
                for base,end in (('A','C'),('B','D')):
                    # Vary first repeat while keeping the follow-up fixed, or vary
                    # the follow-up only. Include a no-follow-up control per repeat.
                    for tap in (18,20,22,24,26):
                        for follow in ((0,22,27,32,37,42) if tap==18 else (0,32)):
                            r=run(m,base,tap-1,end if follow else '',follow-1,direction,start-1)
                            ev=json.loads(r['events'])
                            acts=json.loads(r['acts'])
                            arm=dict(seat=side+1,gap=r['start'],jump_dir=direction,jump_f=start,
                                base=base,repeat_f=tap,end=end if follow else '',follow_f=follow,
                                cast_f=next((t for t,x in acts if 153<=x<=158),0),
                                airborne_f=r['air_start'],first_contact=ev[0][0] if ev else 0,
                                first_air_hit=int(bool(ev and ev[0][4]==1 and ev[0][6]>0 and 3<=ev[0][7]<=19)),
                                air_follow=r['air_follow'],events=r['events'],acts=r['acts'])
                            if writer is None:
                                writer=csv.DictWriter(f,fieldnames=list(arm));writer.writeheader()
                            writer.writerow(arm)
                f.flush()

def job(arg):
    b,s=arg
    with (OUT/f'kyo-{b}-{s}.log').open('xb') as f:
        subprocess.run([sys.executable,'-B',__file__,str(b),str(s)],stdout=f,stderr=f,check=True)
    with (OUT/f'kyo-{b}-{s}.csv').open() as f:return list(csv.DictReader(f))

if __name__=='__main__':
    if len(sys.argv)>1:
        collect(int(sys.argv[1]),int(sys.argv[2]))
    else:
        OUT.mkdir()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            rows=sum(ex.map(job,[(b,s) for b in (25,40,55) for s in (0,1)]),[])
        assert len(rows)==3696
        with (OUT/'pairs.csv').open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        print(len(rows))
