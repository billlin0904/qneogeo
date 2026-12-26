"""Check a fixed confirm rule at every corresponding guard in the ten games."""
from scan import *
import itertools
REPLIES=['cpu','SG','CG','jump','AB','A','2B','throw']
def rule(rows,t):
    # t is the next input. No future ACT or CPU read.
    u=rows[t-1]
    if int(u['daimon_act']) not in range(26,39) or int(u['daimon_contact'])!=32 or int(u['distance'])>70:return 0
    def blocked(z,a):
        return int(z['chizuru_act'])==a and 0<int(z['daimon_stop'])<100 and int(z['daimon_contact'])==32 and int(z['daimon_act']) in range(26,39)
    if u['chizuru_act']=='181' and rows[t-2]['chizuru_act']=='179' and any(blocked(rows[j],179) for j in range(max(1,t-28),t-1)):
        return 181
    if t>21 and u['chizuru_act']=='169' and blocked(rows[t-21],169) and all(rows[j]['chizuru_act']=='169' for j in range(t-21,t)):
        b=rows[t-22]
        if b['daimon_contact']!='32' or b['chizuru_act']!='169' or int(b['daimon_stop'])>=100:return 169
    return 0
def run(c,r,net,neutral):
    logs=read();out=[];tr=[];saved=[];coverage=[]
    for i in range(1,11):
        rows=logs[i]
        triggers={t:act for t in range(2,len(rows)+1) if (act:=rule(rows,t))}
        for a,g in itertools.groupby(rows.values(),lambda z:int(z['chizuru_act'])):
            if a not in (169,179):continue
            seg=list(g)
            w=next((z for z in seg if z['daimon_contact']=='32' and 0<int(z['daimon_stop'])<100 and 26<=int(z['daimon_act'])<=38),None)
            block=int(w['frame']) if w else 0
            trigger=next((t for t in triggers if block and block<t<=block+25 and triggers[t]==(181 if a==179 else 169)),0)
            coverage.append(dict(round=i,act=a,begin=seg[0]['frame'],blocked=block,start=trigger))
        c.load(SRC/f'{149+i}.state')
        point=Path(eng.tmp)/'point.state'
        for f,z in rows.items():
            if f in triggers:
                c.save(point)
                sha=hashlib.sha256(bytes(r)).hexdigest()
                d,p=fighters(r);s=1 if d.x<p.x else -1
                moves=seqs(s)
                real=(i,f) in [(1,1733),(2,664)]
                for move in (['T2','2A','5C','stump','stump2','dashT','T1','5D','2Ahold'] if real else ['T2']):
                    moves['stump2']=list(command('stump','C',s,hold=2,press=4))
                    moves['2Ahold']=[33]*7
                    for k in REPLIES:
                        c.load(point)
                        assert hashlib.sha256(bytes(r)).hexdigest()==sha
                        start,buff=trial(c,r,moves[move],k,s,f,87)
                        row=dict(round=i,act_before=triggers[f],start=f,sign=s,stock=rows[f-1]['meter'],move=move,opp=k,**stats(start,buff))
                        row['ok']=int(row['grip']>0 and row['act']==155 and row['deal']>0 and row['lost']==0)
                        out.append(row)
                        if real and (k=='cpu' or move=='T2' and k=='jump'):
                            for y in buff:tr.append(dict(round=i,move=move,reply=k,**y))
                if real:
                    for k in REPLIES:
                        c.load(point)
                        start,buff=trial(c,r,[orient(96,s)]*70,k,s,f,70)
                        for y in buff:tr.append(dict(round=i,move='hold',reply=k,**y))
                c.load(point)
                saved.append(dict(round=i,start=f,sha=sha))
            c.step(int(z['daimon_pad']),0)
            assert now(r)==tuple(int(z[k]) for k in cols),(i,f)
        print('verified',i,len(rows),len(saved),flush=True)
    assert sum(bool(z['start']) for z in coverage)==len(saved)
    write('observed.csv',coverage);write('cases.csv',saved);write('replies.csv',out);write('traces.csv',tr)
if __name__=='__main__':eng.launch(run)
