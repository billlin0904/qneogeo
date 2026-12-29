"""Paired FBNeo checks for the shared team layer. Offline only."""
import csv
import sys
from pathlib import Path

from review_guard import Match, inputs, measure, word, mask, flip
from lab import hp, POOL
from height_guard import HeightGuard, TEAM, load_table


def write(path, data):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=data[0])
        w.writeheader()
        w.writerows(data)


def opening(m, who, ch, ex, side):
    m.side, m.me, m.them = side, 0x8100+side*512, 0x8300-side*512
    r, a, b = m.r, m.me, m.them
    for lag in range(107, 124):
        m.c.load(POOL/f'{side}-{lag}.state')
        for pos in (0xa84e, 0xa84f, 0xa851):
            r[pos] = ch if side else who
        for pos in (0xa85e, 0xa860, 0xa861):
            r[pos] = who if side else ch
        r[0xa85b], r[0xa86a] = (ex, 0) if side else (0, ex)
        for _ in range(1350):
            m.step(0)
            if r[0xa83b] == 96 and 0 < r[0xa83a] < 70:
                break
        else:
            raise ValueError('intro')
        assert (r[a+112], r[b+112], r[b+0x1d7], r[b+0x171]) == (who, ch, ex, 129-side)
        r[b+0x171] = 1-side  # hand opponent to the second pad in the fixture only
        for _ in range(70):
            m.step(0)
        h,q,x,y = m.sample()[:4]
        if h == q == 104 and x < 25 and (y < 25 or y == 79):
            return lag
    raise ValueError((who, ch, ex, side))


def trial(m, state, seq, kind):
    r, a, b = m.r, m.me, m.them
    m.c.load(state)
    guard = HeightGuard()
    changes = blocks = 0
    first_block = act = last_act = 0
    stop = r[a+0x125]
    start = hp(r,a)
    active=False
    for t in range(80):
        back = 64 if m.face() else 128
        cmd = seq[t] if t < len(seq) else 0
        raw = back|32
        # The three forks must share their approach distance right up to
        # startup. Holding back from neutral can walk out of a short attack.
        active |= 80<=word(r,b+114)<250
        pad = guard.adjust(r, raw, False, a, b) if kind == 'auto' else (back if kind=='high' and active else raw)
        changes += int(kind=='auto' and pad != raw)
        m.step(pad, cmd if m.side else flip(cmd))
        now = r[a+0x125]
        if 0 < now < 128 and (stop>=128 or now>stop):
            if not act:
                act = word(r,b+114)
            if measure(m)[0]:
                blocks += 1
                if not first_block:
                    first_block = t+1
        stop = now
        last_act = word(r,b+114)
        if hp(r,a)<start:
            if not act:
                act = last_act
            break
        if t>len(seq)+10 and last_act in (0,1,2,21,22,23) and not 0<now<128:
            break
    return dict(loss=start-hp(r,a), blocks=blocks, first_block=first_block, act=act, changes=changes)


def lab(out, only=None, defenders=TEAM):
    # v18 paired sources. Test command normals separately from aerial attacks.
    forms = sorted({key[:2] for key in load_table()})
    data = []
    with Match(False) as m:
        anchor, state = m.dir/'anchor.state', m.dir/'test.state'
        for who in defenders:
            for ch,ex in forms:
                if only and ch not in only:
                    continue
                for side in (0,1):
                    lag = opening(m,who,ch,ex,side)
                    m.c.save(anchor)
                    # Supplement the ordinary trials with short jump-ins for
                    # forms whose initial jump never reached a crouching foe.
                    targets = [117,40]
                    if ch in (4,9,11,12,28,34,35):
                        targets.append(88)
                    if ch in (9,11,12,34):
                        targets.append(102)
                    if ch==3:
                        targets.append(33)
                    if ch==11:
                        targets.append(65)
                    for target in targets:
                        m.c.load(anchor)
                        for _ in range(75):
                            if abs(m.gap()-target)<=3:
                                break
                            m.step(128 if m.face()==(m.gap()>target) else 64)
                        for _ in range(16):
                            m.step(0)
                        gap = m.gap()
                        m.c.save(state)
                        if target==33:
                            seqs = [('closeHopC',[144]*2+[0]*11+[2]*3)]
                        elif target==65:
                            seqs = [('tight'+str(t)+k,[144]*2+[0]*(t-2)+[mask(k)]*3)
                                    for t in (18,20,22) for k in ('A','B','D')]
                        elif target==102:
                            seqs = [('late'+str(t)+k,[144]*2+[0]*(t-2)+[mask(k)]*3)
                                    for t in (18,21,24) for k in ('C','D')]
                        elif target==88:
                            seqs = [('hopD',[144]*2+[0]*14+[512]*3),
                                    ('jumpC',[144]*7+[0]*16+[2]*3),
                                    ('hopB',[144]*2+[0]*13+[256]*3)]
                        elif target>90:
                            seqs = [('jumpD',[144]*7+[0]*16+[512]*3),
                                    ('hopC',[144]*2+[0]*14+[2]*3)]
                        else:
                            seqs = [('2D',[32]*5+[mask('2D')]*3),
                                    ('2B',[32]*5+[mask('2B')]*3)]
                            for key in 'AB':
                                if ch in ({6,13,14,15,21,24,29,32,33} if key=='A'
                                          else {0,18,22,23,27,30,31,36}):
                                    seqs.append(('6'+key,[128]*9+[mask('6'+key)]*8))
                        for name,seq in seqs:
                            row = dict(who=who,ch=ch,ex=ex,side=side,lag=lag,gap=gap,move=name)
                            for kind in ('low','high','auto'):
                                z = trial(m,state,seq,kind)
                                row.update({kind+'_'+k:v for k,v in z.items()})
                            data.append(row)
            print('tested',who,len(data),flush=True)
    write(out/'fixtures.csv', data)


def match(src,out):
    """Audit every original tick. Branch from the FIRST different pad per ACT."""
    import copy
    import json
    meta,games,rows = inputs(src)
    data, events = [], []
    count = 0
    with Match(False) as m:
        state = m.dir/'before.state'
        last_round = None
        def stream():
            m.side,m.me,m.them=0,0x8100,0x8300
            for _ in range(meta['intro']):
                m.step(0)
            for item in rows[1:]:
                if item['round_frame']==1:
                    m.c.save(out/f"r{item['round']:02}-start.state")
                m.step(item['p1'])
                if item['round_frame']:
                    assert m.sample()[:7]==tuple(item[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
                    yield item
        for z in stream():
            count += 1
            n, f, i = z['round'], z['round_frame'], z['frame']
            if last_round != n:
                guard = HeightGuard()
                last_round = n
                armed = True
            if i == games[n-1]['end'] or not min(m.sample()[:2]):
                continue
            nextrow = rows[i+1]
            pad = nextrow['p1']
            act = z['opp_act']
            if guard.key is None or act != guard.key[2]:
                armed = True
            before = copy.copy(guard)
            new = guard.adjust(m.r,pad)
            if new == pad:
                continue
            events.append(dict(round=n,f=f+1,label=nextrow['action'],**guard.event))
            if not armed:
                continue
            armed = False
            m.c.save(state)
            record = dict(round=n,start=f+1,global_frame=i+1,label=nextrow['action'],**guard.event)
            for kind in ('old','auto'):
                m.c.load(state)
                local = copy.copy(before)
                losses,blocks,changed = [],[],0
                last = measure(m)[0]
                h = m.sample()[0]
                end=games[n-1]['end']
                extension=0
                for j in range(i+1,min(end+24,i+70)+1):
                    if m.sample()[3] != act or not min(m.sample()[:2]):
                        break
                    if j>end:
                        # No recorded input after KO. Keep the original guard
                        # for one follow-up only and explicitly mark this tail.
                        if kind=='old' or rows[end]['hp']!=0:
                            break
                        extension+=1
                    raw = rows[min(j,end)]['p1']
                    key = local.adjust(m.r,raw) if kind=='auto' else raw
                    changed += int(key!=raw)
                    m.step(key)
                    if kind=='old':
                        assert m.sample()[:7] == tuple(rows[j][s] for s in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
                    touch = measure(m)[0]
                    if touch and not last:
                        blocks.append(f+j-i)
                    last = touch
                    if m.sample()[0]<h:
                        losses.append(f+j-i)
                    h=m.sample()[0]
                record.update({kind+'_loss':z['hp']-h,kind+'_blocks':len(blocks),
                               kind+'_guard_frames':' '.join(map(str,blocks)),
                               kind+'_damage_frames':' '.join(map(str,losses)),
                               kind+'_edits':changed,kind+'_extension':extension})
            m.c.load(state)
            data.append(record)
    write(out/'forks.csv',data)
    write(out/'shadow.csv',events)
    (out/'audit.json').write_text(json.dumps(dict(src=str(src),frames=len(rows)-1,active=count,
            fights=len(games),edits=len(events),forks=len(data)),indent=2),encoding='utf8')
    print(count,len(data),len(events))


def closed(src,states,out,defenders=TEAM):
    """Same actual round starts including carry HP. All later choices are live."""
    from contextlib import ExitStack
    from team import Team, ready, cv2, torch
    import json
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    meta,games,rows=inputs(src)
    assert Path(json.loads((states/'audit.json').read_bytes())['src'])==src.resolve()
    summary=[]
    with ExitStack() as stack:
        team=Team(out,stack)
        m=stack.enter_context(Match(True))
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):
            m.step(0)
        with (out/'steps.csv').open('x',newline='',encoding='utf-8-sig') as stream:
            writer=csv.writer(stream)
            writer.writerow('round f who cpu p1 hp other my_act opp_act gap tag'.split())
            for g in games:
                if g['who'] not in defenders:
                    continue
                n=g['round']
                m.c.load(states/f'r{n:02}-start.state')
                assert ready(m) and tuple(g['start_hp'])==m.sample()[:2]
                team.enter(m,n)
                first=None
                changes=0
                for f in range(1,5601):
                    key,tag=team.step(m)
                    h,q,x,y,d=m.sample()[:5]
                    writer.writerow([n,f,g['who'],g['cpu'],key,h,q,x,y,d,tag])
                    changes+=int(tag=='中段站防')
                    if first is None:
                        if f>g['frames'] or key!=rows[g['first']+f-1]['p1']:
                            first=f
                        else:
                            orig=rows[g['first']+f-1]
                            assert (h,q,x,y,d)==tuple(orig[k] for k in ('hp','opp_hp','my_act','opp_act','gap'))
                    if not min(h,q) or m.r[0xa83a]==m.r[0xa83b]==0:
                        break
                else:
                    raise RuntimeError('no round outcome')
                summary.append(dict(round=n,who=g['who'],enemy=g['cpu'],first_diff=first,
                                    edits=changes,hp=h,q=q,old_hp=g['hp'],old_q=g['enemy_hp'],frames=f))
                print(summary[-1],flush=True)
    write(out/'closed.csv',summary)


def handoff(out):
    """Let all three live controllers take over during a scripted guard."""
    from contextlib import ExitStack
    from team import Team, cv2, torch
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    data=[]
    with ExitStack() as stack:
        team=Team(out,stack)
        m=stack.enter_context(Match(True))
        for who in TEAM:
            for ch,cmd in [(18,'6B'),(6,'6A'),(22,'6B'),(7,'jumpD'),(0,'2B')]:
                opening(m,who,ch,0,0)
                target=117 if cmd=='jumpD' else 40
                for _ in range(75):
                    if abs(m.gap()-target)<=3:
                        break
                    m.step(128 if m.face()==(m.gap()>target) else 64)
                for _ in range(16):
                    m.step(0)
                seq=([144]*7+[0]*16+[512]*3 if cmd=='jumpD' else
                     [mask(cmd[0])]*9+[mask(cmd)]*8)
                for btn in seq:
                    m.step(96,flip(btn))
                if cmd=='jumpD':
                    for _ in range(5):
                        if 80<=m.sample()[3]<125:
                            break
                        m.step(96)
                before=m.sample()
                assert min(before[:2])==104
                team.enter(m,len(data)+1)
                edits=blocks=0
                prev=False
                first=''
                for f in range(50):
                    key,tag=team.step(m)
                    if not first:
                        first=tag
                    edits+=int(tag=='中段站防')
                    contact=measure(m)[0]
                    blocks+=int(contact and not prev)
                    prev=contact
                    if m.sample()[3]!=before[3]:
                        break
                data.append(dict(who=who,ch=ch,cmd=cmd,act=before[3],gap=before[4],
                                 first=first,edits=edits,blocks=blocks,loss=104-m.sample()[0]))
    write(out/'handoff.csv',data)


if __name__=='__main__':
    dest = Path(sys.argv[2]).resolve()
    dest.mkdir(exist_ok=True,parents=True)
    if sys.argv[1]=='lab':
        lab(dest,list(map(int,sys.argv[3:])))
    elif sys.argv[1]=='fighter':
        lab(dest,defenders=(int(sys.argv[3]),))
    elif sys.argv[1]=='closed':
        closed(Path(sys.argv[3]),Path(sys.argv[4]),dest,tuple(map(int,sys.argv[5:])) or TEAM)
    elif sys.argv[1]=='handoff':
        handoff(dest)
    else:
        match(Path(sys.argv[1]),dest)
