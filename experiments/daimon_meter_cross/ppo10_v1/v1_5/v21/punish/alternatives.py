"""Test contact and damage of the alternatives, keep the same 21 starts and 8 responses."""
from check import *
def run(c,r,net,neutral):
    logs=read()
    rows=[]
    with (B/'cases.csv').open(encoding='utf-8-sig') as f:
        before={(int(z['round']),int(z['start'])):z['sha'] for z in csv.DictReader(f)}
    tick=Path(eng.tmp)/'tick.state'
    for i in range(1,11):
        c.load(SRC/f'{149+i}.state')
        for t,z in logs[i].items():
            if (i,t) in before:
                assert hashlib.sha256(bytes(r)).hexdigest()==before[i,t]
                a=rule(logs[i],t)
                c.save(tick)
                d,p=fighters(r);s=1 if d.x<p.x else -1
                hold=2 if a==181 else 1
                moves={'stump':list(command('stump','C',s,hold=hold,press=4 if hold==2 else 3)),
                       'jab':[orient(96,s)]*(10 if a==181 else 7)+[33]*6}
                for name,seq in moves.items():
                    for reply in REPLIES:
                        c.load(tick)
                        start,buff=trial(c,r,seq,reply,s,t,87)
                        result=stats(start,buff)
                        hit=next((u['f'] for u in buff if (u['d']==142 and 400<=u['p']<500 if name=='stump' else u['d']==88 and u['opp']<start[1])),0)
                        rows.append(dict(round=i,start=t,move=name,act_before=a,reply=reply,
                                  confirmed=hit,success=int(hit>0 and result['deal']>0 and not result['lost']),**result))
                c.load(tick)
            c.step(int(z['daimon_pad']),0)
    assert len(rows)==len(before)*16
    write('alternatives.csv',rows)
if __name__=='__main__':eng.launch(run)
