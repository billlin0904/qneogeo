"""Replay confirmed contacts without touching the recording or PPO checkpoint."""
import csv
import json
from pathlib import Path
import sys
from punish import PunishDriver, AFTER_CHIP
from strategy import Book, ROOT, INDEX
from lab import Match, digest, flip, mask
from calibrate import setup


def write(path, rows):
    with path.open('x', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def probe(m, d, begin, defense, n=110):
    # Input overrides here belong only to the test dummy, never the live driver.
    original = m.step
    life, prev = m.sample()[:2]
    if defense != 'cpu':
        m.r[m.them+0x171] = 1-m.side
        def practice(pad):
            key = 96 if defense == 'low' or (defense=='after' and m.sample()[1]<104) else 64
            if defense=='after' and m.sample()[1]==104:
                key = 0
            original(pad, flip(key) if m.face() else key)
        m.step = practice
    choice = None
    hits, keys = [], []
    try:
        for t in range(n):
            button = d.poll()
            if button is None:
                if d.forced is not None:
                    from single_live import pick
                    choice = begin+t
                    # A forced guard punish must work without a PPO call or RNG.
                    button, top, info = pick(d, None, None)
                    assert not top and info['source']=='punish_169' and info['prob'] is None
                elif t == 0 and defense in ('after','blocked'):
                    button = d.choose(INDEX['poke'])
                else:
                    break
            keys.append(button)
            d.tick(button)
            h,p,x,y,g,q,bar,*_ = m.sample()
            if p < prev:
                hits.append([begin+t,x,q,prev-p])
            prev = p
    finally:
        m.step = original
    return dict(forced=choice,damage=sum(hit[-1] for hit in hits),taken=life-h,peak=max([0]+[v[2] for v in hits]),
                meter=bar,hits=json.dumps(hits),buttons=json.dumps(keys))


def mirror(src, dest):
    meta = json.loads((src/'manifest.json').read_bytes())
    assert meta['model_sha256'] == digest(ROOT/'runs/v03/model/chizuru_ppo.pt')
    book = Book(ROOT/'runs/v03')
    contacts, trials = [], []
    with Match() as m:
        m.me,m.them,m.side = 0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        for i,row in enumerate(csv.DictReader((src/'frames.csv').open()),1):
            assert i == int(row['frame']) and int(row['p2']) == 0
            h,p,x,y,g,q,stock,*_ = m.sample()
            candidate = (row['opp_act']=='169' and row['my_act']=='36' and int(row['hp']) == h-1)
            if candidate:
                m.c.save(m.dir/f'{i}.state')
                contacts.append((i,g,int(row['p1'])))
            m.step(int(row['p1']))
            if int(row['round_frame']):
                assert list(m.sample()[:7]) == [int(row[k]) for k in 'hp opp_hp my_act opp_act gap combo meter'.split()], i
        print('matched original frames',i,contacts,flush=True)
        for f,g,button in contacts:
            for defense in ('cpu','stand','low'):
                for stock in (0,1):
                    m.c.load(m.dir/f'{f}.state')
                    assert m.sample()[6] == 0
                    if stock:
                        m.r[m.me+0x1e2] = 1
                    d = PunishDriver(m,book)
                    d.tick(button)
                    assert d.chip is not None
                    v = probe(m,d,f+1,defense,150)
                    trials.append(dict(chip=f,gap=g,defense=defense,practice_meter=stock,**v))
    write(dest/'punish.csv',trials)
    assert len(trials)==18
    for a in trials:
        assert a['forced']==a['chip']+AFTER_CHIP and a['taken']==0
        hit = json.loads(a['hits'])
        assert [s[2] for s in hit]==[1,2,3], a
        assert [s[1] for s in hit]==[98 if a['gap']<=46 else 106,212,178 if a['practice_meter'] else 142]
    print('passed',len(trials))


def roster(part, parts, dest):
    book = Book(ROOT/'runs/v03')
    rows = []
    with Match() as m:
        for foe in range(part,38,parts):
            for side in (0,1):
                for wall in (0,1):
                    setup(m,foe,side,wall,0,0)
                    for distance in ('near','far'):
                        if distance=='far':
                            for _ in range(14):
                                m.step(128 if side else 64)
                            for _ in range(18):
                                m.step(0)
                        start = m.dir/'before.state'
                        m.c.save(start)
                        for stock,defense in ([(0,'after'),(1,'after'),(1,'blocked')] if distance=='near' else [(1,'after')]):
                            m.c.load(start)
                            m.r[m.me+0x1e2] = stock
                            d = PunishDriver(m,book)
                            gap=m.gap()
                            v = probe(m,d,1,defense,130)
                            keys = json.loads(v['buttons'])
                            route=[s[1] for s in json.loads(v['hits'])]
                            if defense=='blocked' or distance=='far':
                                # The original driver's recovery includes auto-guard.
                                # Allow neutral/back/down-back, never a second button.
                                guards = (0,128,160) if side else (0,64,96)
                                ok = (all(k in guards for k in keys[6:]) and v['meter']==stock
                                      and (route==[99] if distance=='far' else not route))
                            else:
                                ok = (route==[98,212,178 if stock else 142] and v['peak']==3
                                      and [s[2] for s in json.loads(v['hits'])]==[1,2,3] and v['meter']==0)
                            rows.append(dict(foe=foe,side=side,wall=wall,distance=distance,gap=gap,
                                             stock=stock,defense=defense,ok=int(ok),**v))
                        m.c.load(start)
    write(dest/f'roster-{part}.csv', rows)
    print(part, len(rows), sum(r['ok'] for r in rows))
    assert rows and all(r['ok'] for r in rows)


if __name__ == '__main__':
    if sys.argv[1]=='mirror':
        mirror(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        roster(int(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))
