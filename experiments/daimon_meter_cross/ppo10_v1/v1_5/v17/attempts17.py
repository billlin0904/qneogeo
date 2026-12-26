"""Descriptive funnel for the additional PPO decisions. Never used by Live."""
from pathlib import Path
import csv,gzip,time,sys,collections
from audit17 import B
def scan(wait=False):
    results=B/'results'
    with (results/'attempts.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('id start chosen nash bayes stock gap hitD tookD hitA sentHead hitHead caught label'.split())
        for i in range(5100):
            path=B/'runs'/'new'/f'{i:04d}.json'
            while wait and not path.exists():time.sleep(2)
            assert path.exists()
            blob=gzip.decompress(path.with_suffix('.csv.gz').read_bytes())
            if b'pick17:' not in blob:continue
            rows=blob.splitlines()[1:]
            for k,raw in enumerate(rows):
                if b'pick17:' not in raw:continue
                parts=raw.split(b'pick17:',1)[1].split(b"'",1)[0].decode().split(':')
                action,nash,bayes,risk,lam,stock,gap=parts
                if action not in ('early','late','probe'):continue
                h,p=(104,104) if not k else map(int,rows[k-1].split(b',',5)[3:5])
                jd=taken=jab=send=head=catch=0
                end='end'
                for j,z in enumerate(rows[k:k+115],1):
                    dat=z.split(b',',13)
                    own,opp,d,t=map(int,dat[3:7])
                    label=dat[2].decode()
                    if not label.startswith('v17_') and not send:break
                    if j>1 and b'pick17:' in z:break
                    if not taken and own<h and not jd:taken=k+j
                    if opp<p and not 26<=t<=39:
                        if d==123 and not jd:jd=k+j
                        if d==80 and jd and not jab:jab=k+j
                        if d==209 and send and jab:head=k+j
                    if label.startswith('v17_3c') and not send:send=k+j
                    if label.startswith('v17_'):end=label
                    if head and d in (155,156) and 400<=t<500:
                        catch=k+j;break
                    h,p=own,opp
                    if taken or min(h,p)<=0:break
                w.writerow([i,k+1,action,nash,bayes,stock,gap,jd,taken,jab,send,head,catch,end])
            if i%500==0:print(i,flush=True)
    print('complete',flush=True)
if __name__=='__main__':scan('--follow' in sys.argv)

