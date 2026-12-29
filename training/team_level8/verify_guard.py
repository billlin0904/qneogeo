"""Cold-replay the old team recording. Branch only at automatic live triggers."""
import sys,csv,json,datetime,copy
from pathlib import Path
from review_guard import ROOT,inputs,replay,Match,mask,flip
sys.path.insert(0,str(ROOT.parent/'chizuru/v03'))
from after_guard import AfterGuard, IORI, CHIZURU, DAIMON, window, impact, routine, GUARD_STUN
from lab import hp,word

DEFENSES=('cpu','4','1','ab','jab','up')
# Expectations from manual probes. Never imported by the team controller.
EXPECTED={(1,417):5,(1,812):1,(1,1317):1,(1,2600):1,(1,2752):5,(1,3440):1,
          (4,399):1,(4,435):1,(5,878):3,(5,1125):3}

def test(src):
    out=ROOT/'reviews'/('auto-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(parents=True)
    print('OUT',out,flush=True)
    meta,games,rows=inputs(src)
    trace=[];snap=[];blocks=[]
    with Match(False) as m:
        for z in replay(m,meta,rows):
            n,f=z['round'],z['round_frame']
            if f==1:
                a=AfterGuard(z['who'])
                blocks.append(a.events)
            # Teacher forcing. Review each window with the actual roster, positions
            # and prior buttons. Fork before issuing the very first replacement key.
            before=bool(a.active)
            prev_gap=a.last_gap
            k=a.next(m,f+1)
            if a.active and not before:
                path=m.dir/f'open-{n}-{f}.state'
                m.c.save(path)
                state=(prev_gap,a.active.copy())
                snap.append((n,f,path,state,k))
                # Original game continues without any replacement input.
                a.active=a.option=None
        print('blocks',list(map(len,blocks)),'triggers',len(snap),flush=True)
        for n,f,path,(last,event),key in snap:
            who=games[n-1]['who']
            for d in DEFENSES:
                m.c.load(path)
                r=m.r
                if d!='cpu':r[0x8471]=1
                b=AfterGuard(who)
                b.block={k:event[k] for k in ('block','defense','origin','contact_gap')}
                b.last_gap=last
                assert b.next(m,f+1)==key
                base=b.active
                h0,q0=m.sample()[:2]
                seq=[]
                for i in range(121):
                    send=f+1+i
                    pad=key if not i else b.next(m,send)
                    if pad is None:break
                    if d=='cpu':p2=0
                    elif d=='ab':p2=mask('6AB') if i%2==0 else 0
                    elif d=='jab':p2=33 if i%2==0 else 32
                    elif d=='up':p2=16
                    else:p2=mask(d)
                    m.step(pad,flip(p2) if m.face() else p2)
                    seq.append(pad)
                h,q,x,y,gap,cnt,*_=m.sample()
                trace.append(dict(round=n,who=who,response=d,**base,loss=h0-h,damage=q0-q,buttons=seq))
            print(n,event['block'],'->',event['send'],[v['damage'] for v in trace[-6:]],
                  len(trace[-6]['hits']),trace[-6].get('reason'),flush=True)
    (out/'trials.json').write_text(json.dumps(trace,ensure_ascii=False,indent=1),encoding='utf8')
    (out/'blocks.json').write_text(json.dumps(blocks,indent=1),encoding='utf8')
    csvrows=[]
    for z in trace:
        csvrows.append({k:v for k,v in z.items() if k not in ('hits','buttons')}|
                       dict(combo=len(z['hits']),first=z['hits'][0]['f'] if z['hits'] else ''))
    assert csvrows, 'no automatic punish windows'
    with (out/'trials.csv').open('x',encoding='utf-8-sig',newline='') as file:
        wr=csv.DictWriter(file,fieldnames=list(csvrows[0]));wr.writeheader();wr.writerows(csvrows)
    for k,expected in EXPECTED.items():
        matched=[z for z in trace if (z['round'],z['block'])==k]
        assert len(matched)==6 and all(z['started'] and z['loss']==0 and len(z['hits'])>=expected for z in matched),k
    assert all(len(z['hits']) and not z['loss'] for z in trace)
    print('PASS',len(snap),len(trace))

if __name__=='__main__':test(Path(sys.argv[1]))
