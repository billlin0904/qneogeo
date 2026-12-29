"""Replay every input and separately check the mixed-policy draw and all posterior updates."""
from fixtures import *
from policy import Corner, CUES, GAME, labels
from corner_moves import COLS
from random import Random
from math import isclose

def write_table(path,columns,rows):
    with path.open('w',newline='',encoding='utf8') as out:
        wr=csv.writer(out);wr.writerow(columns.split());wr.writerows(rows)

def by_draw(names,p,u):
    for a,w in zip(names,p):
        u-=w
        if u<0:return a
    raise ValueError('weights')

def audit_posterior(n,seed,events,decisions):
    rng=Random(seed+980020)
    old={name:[0.0]*len(COLS) for name in GAME['games']}
    k=0
    switched=0
    for e in events:
        if e['event']=='choose':
            ctx=e['ctx']; g=GAME['games'][ctx]
            assert e['counts']==old[ctx]
            assert abs(sum(e['pi'])-1)<1e-9 and min(e['pi'])>=0
            assert abs(sum(e['q'])-1)<1e-9 and min(e['q'])>0
            assert all(isclose(p,(h+.5)/(sum(e['counts'])+3)) for h,p in zip(old[ctx],e['q']))
            loss=max(sum((p-w)*x for p,w,x in zip(g['p'],e['pi'],col)) for col in zip(*g['M']))
            assert loss<=1.5000001
            draw=rng.random()
            prior=by_draw(labels(ctx),g['p'],draw)
            assert by_draw(labels(ctx),e['pi'],draw)==e['selected']
            changed=prior!=e['selected']
            switched+=changed
            decisions.append([n,e['frame'],e['origin'],ctx,e['gap'],e['act'],draw,prior,e['selected'],e['weight'],int(e['pi']!=g['p']),int(changed),max(0,loss),*e['q']])
        elif e['event']=='observe':
            if e['label'] in COLS:
                k+=1
                h=old[e['ctx']]
                h[:]=[.85*x+int(col==e['label']) for x,col in zip(h,COLS)]
                assert h==e['counts']
        assert e['seen']==k
    return switched

def verify(root):
    live=(root/'schedule.json').exists()
    source=root if live else V1/'fresh10_live'
    plan=ref.read(source/'schedule.json')
    src=ref.read(root/('source.json' if live else 'source0.json'))
    if not live:
        assert all(ref.read(root/f'source{k}.json')==src for k in [1,2])
    else:
        assert src==ref.read(ROOT/'finalpairs/source0.json')
    for name in ['guard.py','ground.py','match.py','worker.py']:
        assert src[name]==ref.sha(V1/name)
    assert src['viewer']==ref.sha(V1/'watch_guard.py')
    for name in ['series.py','wall_worker.py','policies.json','corner_moves.py','policy.py']:
        assert src[name]==ref.sha(ROOT/name)
    cfg,hashes=ref.versions()
    assert len(plan)==10
    history=ref.read(V1/'fresh10_live/schedule.json') if live else []
    for field in ('lag','state','daimon_seed','iori_seed'):
        assert len(set(x[field] for x in plan+history))==len(plan+history)
    start=1
    checks=[];grabs=[];decisions=[];heads=[];targets=[]
    if live:
        bygame={int(n):list(tape) for n,tape in itertools.groupby(ref.rows(root/'frames.csv'),lambda x:x['round'])}
        assert len(bygame)==10
    with lab() as c:
        for n,task in enumerate(plan,1):
            base=root/f'r{n:02}'
            game=ref.read(base/'result.json')
            tape=bygame[n] if live else ref.rows(base/'frames.csv')
            assert game['game']==n==task['game']
            assert all(game[k]==task[k] for k in ('lag','daimon_seed','iori_seed'))
            assert game['frames']==len(tape)
            if live:
                assert game==ref.read(root/'results.json')[n-1]
                assert game['video_first']==start
                assert len(tape)==game['video_ko']-start+1
                start=game['video_ko']+1+(96 if n<10 else 180)
            meta=base/'native_iori/policy.json'
            assert cfg==ref.normalized(meta) and ref.read(meta)['seed']==task['iori_seed']
            state=source/f"{task['lag']}.state"
            assert ref.sha(state)==task['state']
            c.load(state)
            d,i=fb.fighters(c.ram())
            assert (d.character,i.character,life(d),life(i))==(2,27,104,104)
            events=[]
            controller=Corner(task['iori_seed'],events.append)
            caught=blocked=False
            counts=collections.Counter()
            triggers=[]
            for f,r in enumerate(tape,1):
                pad=controller.process(d,i,int(r['original_pad']))
                assert (n,f,pad,controller.note)==(int(r['round']),int(r['frame']),int(r['iori_pad']),r['rule']),(n,f)
                old_i=i
                c.step(int(r['daimon_pad']),pad)
                d,i=fb.fighters(c.ram())
                block=d.animation==123 and i.routine in (0x1d130,0x1d154) and i.contact_flags&96==32
                grab=400<=i.animation<500
                expected=(d.animation,i.animation,life(d),life(i),d.x,i.x,int(grab and not caught),int(block and not blocked),life(old_i)-life(i))
                fields='daimon_act iori_act daimon_hp iori_hp daimon_x iori_x grabbed block taken'
                assert expected==tuple(int(r[k]) for k in fields.split()),(n,f)
                video=game['video_first']+f-1 if live else ''
                if grab and not caught:
                    grabs.append([n,f,video,d.animation,i.animation,r['before_gap'],r['daimon_action']])
                if r['rule'] in ('evade','step_down','ukemi','rush_grab','jab_block','wall_watch') or r['rule'].startswith('wall_') and r['rule'] not in ['wall_follow','wall_escape']:
                    triggers.append((f,r['rule']))
                if d.animation==209 and expected[-1]>0:
                    recent=triggers[-1] if triggers and f-triggers[-1][0]<30 else ('','')
                    heads.append([n,f,video,i.x,old_i.y,i.animation,expected[-1],*recent])
                caught,blocked=grab,block
                counts['tenchi']+=int(expected[6] and d.animation==155)
                counts['throw']+=expected[6]
                counts['jd_guard']+=expected[7]
                counts['specific']+=int('far14:27-0' in r['events'])
                counts['evade']+=int(r['rule']=='evade')
                counts['ground']+=int(r['rule'] in ('step_down','ukemi','rush_grab','jab_block'))
            assert life(i)==game['iori'] and life(d)==game['daimon']
            assert game['result']==('W' if life(i)>life(d) else 'L' if life(i)<life(d) else 'D')
            assert all(game[k]==v for k,v in counts.items())
            assert events==[json.loads(line) for line in (base/'bayes.jsonl').read_text().splitlines()]
            flips=audit_posterior(n,task['iori_seed'],events,decisions)
            assert controller.seen==game['seen']
            assert game['corner']==sum(e['event']=='choose' for e in events)
            assert game['changed']==sum(e['event']=='choose' and e['pi']!=e['prior_p'] for e in events)
            for z in events:
                if z['event'] not in ('choose','cover'):continue
                begin=z['origin']
                horizon=tape[begin-1:begin+29]
                targets.append([n,begin,z.get('ctx','cover'),z.get('selected','guard'),len(horizon),
                   int(any(int(a['taken'])>0 and a['daimon_act']=='209' for a in horizon)),sum(int(a['grabbed']) for a in horizon),
                   sum(int(a['dealt']) for a in horizon),sum(int(a['taken']) for a in horizon)])
            checks.append(dict(game=n,frames=len(tape),state=task['state'],terminal=hashlib.sha256(c.ram()).hexdigest(),
              observations=controller.seen,changed_draws=flips,log=ref.sha(base/'bayes.jsonl'),trace=None if live else ref.sha(base/'frames.csv')))
    assert len(checks)==10
    if live:assert ref.read(root/'recording.json')['frames']==start-1
    write_table(root/'grabs.csv','round frame video_frame daimon_act iori_act before_gap action',grabs)
    write_table(root/'posterior.csv','round frame origin context gap act u prior selected weight changed_pi changed_draw worst_loss '+' '.join('q_'+k for k in COLS),decisions)
    write_table(root/'heads.csv','round frame video_frame x previous_y iori_act hp_loss trigger last_rule',heads)
    write_table(root/'wall.csv','round origin ctx selected window head30 grab30 dealt30 taken30',targets)
    total=sum(x['frames'] for x in checks)
    data=dict(verified_frames=total,games=checks,hashes=hashes,trace=ref.sha(root/'frames.csv') if live else None)
    (root/'verified.json').write_text(json.dumps(data,indent=2))
    print('Verified',total,'frames',len(grabs),'captures',len(targets),'corner events',sum(x[5] for x in targets),'head',sum(x[6] for x in targets),'grabs under 30f',sum(x['changed_draws'] for x in checks),'switched')
if __name__=='__main__':verify(ROOT/sys.argv[1])
