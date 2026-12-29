"""Matched replay test for shared-v2 against the previous live team recording."""
from pathlib import Path
import sys,json,csv,datetime
from collections import Counter
from review_guard import ROOT,Match,inputs,mask,flip
from lab import hp
sys.path.insert(0,str(ROOT.parent/'chizuru/v03'))
from after_guard import AfterGuard,impact,routine

def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def key(r):return int(r['game']),int(r['block'])

def trial(m,path,game,rows,b,mode):
    m.c.load(path)
    bot=AfterGuard(game['who'])
    start=game['first']-1
    send=None
    first=None
    damage=0
    count=0
    covered=''
    cost=0
    rolled=False
    lost=0
    note=''
    move='pass'
    prev=rows[start+b]
    impact_result=''
    assert m.sample()[:7]==tuple(prev[t] for t in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
    for f in range(b+1,min(game['frames'],b+174)+1):
        z=rows[start+f]
        pad=bot.next(m,f)
        if pad is not None and send is None:
            send=f
            move='cover' if bot.hold else 'C'
            covered=bot.hold['guard'] if bot.hold else ''
            stock=m.sample()[6]
            if mode!='cpu':m.r[m.them+0x171]=1
            gap=m.gap()
            height=bot.active['height'] if bot.active else None
            h,q=m.sample()[:2]
        if send is None:
            if not bot.block or bot.block['block']!=b:break
            m.step(z['p1'])
            assert m.sample()[:7]==tuple(z[t] for t in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
            continue
        if move=='C' and (pad is None or bot.outcome):
            note=bot.outcome['reason'] if bot.outcome else 'released'
            break
        if move=='cover' and f>=send+(50 if covered=='roll' else 24):break
        if pad is None:pad=z['p1']
        second=0
        if mode!='cpu':
            d=f-send
            second={'stand':64,'low':96,'jab':33 if not d%2 else 32,
                    'ab':mask('6AB') if not d%2 else 0,'jump':16}[mode]
            if m.face():second=flip(second)
        m.step(pad,second)
        p,r,x,y,_,_,*_=m.sample()
        if covered=='roll' and x==57:rolled=True
        cost=max(cost,stock-m.sample()[6])
        if move=='cover' and not note and (p<h or (impact(m.r,m.me) and not covered=='roll')):
            note='blocked' if impact(m.r,m.me) else 'damage'
            impact_result=hex(routine(m.r,m.me))
        if r<q-damage:
            if first is None:first=f
            damage=q-r
            count+=1
        lost=h-p
        if p==0 or r==0:
            note='ko'
            break
    if send is None:return
    return dict(game=game['round'],block=b,who={2:'大門',27:'八神',15:'神樂'}[game['who']],
                foe=game['enemy'],mode=mode,send=send,move=move,gap=gap,height=height,
                first=first,count=count,damage=damage,lost=lost,reason='roll' if rolled else note,
                state=impact_result,cover=covered,cost=cost)

def test(src,cache,out,expected=17):
    meta,games,rows=inputs(src)
    sel={key(z):z for z in read(src/'guard_pass.csv') if z['all_hit']=='1' and not int(z['original'])&2 and z['impact_act'] in ('98','99')}
    previous={key(z):z for z in read(src/'after_guard.csv')}
    assert len(sel)==expected
    results=[]
    out.mkdir(parents=True)
    print('OUTPUT',out,flush=True)
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        for e in json.loads((cache/'index.json').read_bytes()):
            n,f=k=key(e)
            path=cache/f'{n}_{f}.state'
            modes=['cpu']
            new=trial(m,path,games[n-1],rows,f,'cpu')
            if k in sel or (new and new['move']=='C'):
                modes+=['stand','low','jab','jump','ab']
            for d in modes:
                z=new if d=='cpu' else trial(m,path,games[n-1],rows,f,d)
                row=z or dict(game=n,block=f,who={2:'大門',27:'八神',15:'神樂'}[e['who']],
                              foe=games[n-1]['enemy'],mode=d,move='pass')
                row.update(target=int(k in sel),old_send=previous.get(k,{}).get('send',''),
                           old_loss=previous.get(k,{}).get('actual_loss',''),
                           old_hit=previous.get(k,{}).get('first',''),origin=e['origin'],act=e.get('act'))
                results.append(row)
    with (out/'trials.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for z in results for k in z)))
        w.writeheader()
        w.writerows(results)
    cpu=[r for r in results if r['mode']=='cpu']
    print('All',len(cpu),Counter((r['move'],bool(r.get('first'))) for r in cpu))
    print('Target',Counter((r['mode'],bool(r.get('first'))) for r in results if r['target']))
    print('Cover',[(key(r),r['old_loss'],r['lost'],r['reason']) for r in cpu if r['move']=='cover'])
    print('Lost previous hits',[(key(r),r['move']) for r in cpu if r['old_hit'] and not r.get('first')])
    print('Extra',[(key(r),r.get('reason')) for r in cpu if not r['target'] and not r['old_send'] and r['move']=='C'])
    assert len(cpu)==sum(e['event']=='block' for e in map(json.loads,(src/'after_guard.jsonl').read_text(encoding='utf8').splitlines()))
    assert sum(r['target'] for r in results)==expected*6
    assert all(r.get('first') and r['lost']==0 for r in results if r['target'])
    assert all(r['move']=='cover' and r['lost']<=int(r['old_loss']) for r in cpu if r['who']=='八神' and r['old_send'] and r['old_loss'] and int(r['old_loss'])>0)
    assert all(r['reason']=='roll' and r['cost']==1 and r['lost']==0 for r in cpu if r.get('cover')=='roll')
    print('PASS')

if __name__=='__main__':
    test(Path(sys.argv[1]),Path(sys.argv[2]),ROOT/'reviews'/('shared-v2-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')),
         int(sys.argv[3]) if len(sys.argv)>3 else 17)
