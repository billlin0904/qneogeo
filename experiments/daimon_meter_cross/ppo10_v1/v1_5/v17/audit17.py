"""Validate compressed traces and final HP. Only track ACTs on real damage frames."""
import csv,gzip,hashlib,json,sys,io
from collections import Counter
from pathlib import Path
B=Path(__file__).resolve().parent
FORMS=[(i,0) for i in range(38)]+[(i,1) for i in (0,3,4,5,6,7,8,16,21,22,23,26,36)]
BASE_KEYS='id cpu ex side lag seed sha frames outcome hp opp trace'.split()
FIELDS=BASE_KEYS+'timeout picks observations censored adapted bayes_change final_change budget budget_peak jump_action early late guard stand_d probe stop link_request link_rejected v17_tenchi v17_hell all_tenchi all_hell'.split()
def audit(arm,i):
    path=B/'runs'/arm/f'{i:04d}.json'
    x=json.loads(path.read_bytes())
    rep,ix=divmod(i,102);kind,side=divmod(ix,2)
    assert (x['id'],x['cpu'],x['ex'],x['side'],x['lag'],x['seed'])==(i,*FORMS[kind],side,150+rep,170000+rep)
    data=path.with_suffix('.csv.gz').read_bytes()
    assert hashlib.sha256(data).hexdigest()==x['trace']
    s=Counter();trace=[];prevh=prevk=104
    combo=None
    count=last=0;owner=''
    lines=gzip.decompress(data).decode('utf8').splitlines()
    for row in csv.reader(lines[1:]):
        count+=1
        frame,pad,name,h,k,d,p,dx,px,y,m,om,clock,ev=row
        assert int(frame)==count
        h,k=int(h),int(k)
        assert 0<=h<=104 and 0<=k<=104,(i,h,k)
        if '17' in ev:
            for item in ev.strip('[]').replace("'","").split(', '):
                parts=item.split(':')
                if parts[0]=='pick17':
                    _,owner,nash,bayes,risk,lam,stock,gap=parts
                    last=count;s['picks']+=1;s[owner]+=1
                    s['jump_action']+=int(owner in ('early','late','probe'))
                    s['adapted']+=float(lam)>0
                    s['bayes_change']+=bayes!=nash
                    s['final_change']+=owner!=nash
                    s['budget']+=float(risk)>=.0399999
                    s['budget_peak']=max(float(risk),s['budget_peak'])
                    assert float(risk)<=.040001
                if parts[0]=='obs17':
                    if parts[1]=='censored':s['censored']+=1
                    else:s['observations']+=1
                if parts[0]=='stop17' or item=='v17_jab_stop':s['stop']+=1
                if item.startswith('v17_3c_'):
                    s['link_request']+=1
                    if not(prevd=='80' and prevdamage):s['link_rejected']+=1
        damage=k<prevk and not 26<=int(p)<=39
        if h<prevh:combo=None
        if damage and d=='123':
            combo=[count,0,0,0,0,owner if name=='v17_jump_d' and count-last<45 else 'legacy']
        elif combo:
            f,jab,head,catch,jg,source=combo
            if count-f>160:combo=None
            elif damage and d=='80' and 1<=count-f<=35:
                combo[1]=count;combo[4]=abs(int(dx)-int(px))
            elif damage and d=='209' and jab and 1<=count-jab<=25:combo[2]=count
            elif head and 0<count-head<=22 and d in ('155','156') and 400<=int(p)<500 and not catch:
                combo[3]=count;typ='tenchi' if d=='155' else 'hell'
            elif catch and damage and 400<=int(p)<500:
                s['all_'+typ]+=1
                if source in ('early','late'):s['v17_'+typ]+=1
                trace.append([i,x['cpu'],x['ex'],side,source,typ,f,jab,jg,head,catch,count]);combo=None
            elif damage:combo=None
        prevh,prevk,prevd,prevdamage=h,k,d,damage
    assert (count,h,k)==(x['frames'],x['hp'],x['opp'])
    s['timeout']=int(min(h,k)>0)
    assert min(h,k)==0 or int(clock)==0
    assert x['outcome']==('W' if h>k else 'L' if h<k else 'D')
    if x['outcome']!='W':assert path.with_suffix('.state').stat().st_size>100000
    if arm=='base':assert s['picks']==0
    return [x[a] if a in x else s[a] for a in FIELDS],trace

def main(arm):
    dst=B/'results'
    with (dst/f'games_{arm}.csv').open('w',newline='') as gw,(dst/f'links_{arm}.csv').open('w',newline='') as cw:
        g=csv.writer(gw);c=csv.writer(cw);g.writerow(FIELDS)
        c.writerow('id cpu ex side source type jump_hit jab_hit jab_gap head_hit catch throw_damage'.split())
        for i in range(5100):
            row,tr=audit(arm,i);g.writerow(row);c.writerows(tr)
            if i%500==499:print(arm,i+1,flush=True)
    print('verified',arm,5100)
if __name__=='__main__':main(sys.argv[1])

