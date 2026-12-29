"""Recompute Level 8 results from recorded games, not training wins."""
import csv,json,math,sys
from collections import Counter
from pathlib import Path
from strategy import ROOT,NAMES,load,digest,torch,np,HERE
from lab import POOL

def rows(folder,pattern):
    for path in sorted(folder.glob(pattern)):
        with path.open(encoding='utf-8-sig') as fh:yield from csv.DictReader(fh)
def write(path,fields,records):
    with path.open('x',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(fields.split());w.writerows(records)
def analyze(a,b,dest):
    torch.set_num_threads(1)
    frozen=json.loads((a/'previous.json').read_bytes())
    assert all(digest(ROOT/k)==v for k,v in frozen.items())
    assert all(digest(a/k)==digest(b/k) for k in ['clocks/clocks.json','games.json','grid/branches.csv','matrix.csv'])
    dest.mkdir()
    roster={int(r['角色ID']):r['角色'] for r in rows(POOL.parent,'roster.csv')}
    train=[];exposure={}
    for folder,label in [(a,'v0.3'),(b,'v0.3.1')]:
        net,book=load(folder)
        ck=folder/'model/chizuru_ppo.pt'
        data=torch.load(ck,map_location='cpu',weights_only=True)
        assert data['iter']==80 and data['train']==digest(a/'trainer_snapshot.py' if folder==a else HERE/'train_ppo.py')
        assert data['old']==digest((ROOT/'runs/v01' if folder==a else a)/'model/chizuru_ppo.pt')
        assert all(torch.isfinite(p).all() for p in net.parameters())
        prev=torch.load(folder/'model/initial.pt',map_location='cpu',weights_only=True)
        assert not torch.equal(prev['model']['actor.weight'],data['model']['actor.weight'])
        steps=list(rows(folder,'model/steps-*.csv'))
        drills=list(rows(folder,'model/drill-*.csv'))
        episodes=list(rows(folder,'model/rounds-*.csv'))
        assert len({(r['cpu'],r['side']) for r in episodes})==76
        w=Counter(r['outcome'] for r in episodes)
        last=list(rows(folder,'model/training.csv'))[-1]
        assert [int(last[k]) for k in ('decisions','drills','frames','completed','wins')]==[len(steps),len(drills),sum(int(r['duration']) for r in steps),len(episodes),w['W']]
        for kind,l in [('cpu',steps),('drill',drills)]:
            exposure[label+'_'+kind]=Counter(r['action'] for r in l)
        wake=sum(r['action'].startswith('wake_') for r in steps)
        train.append(f"|{label}|{len(steps):,}|{len(drills):,}|{int(last['frames']):,}|{wake}|{w['W']} / {w['L']} / {w['D']}|{last['seconds']}|")
    cells=list(rows(a,'matrix.csv'))
    branches=list(rows(a,'grid/branches.csv'))
    assert len(branches)==8144 and sum(int(r['count']) for r in cells)==sum(r['response']!='hitguard' for r in branches)
    def gid(r):return int(r['cpu']),int(r['side'])
    stats={};series=[];decisions=[];pairs=[]
    for tag,folder,arm,label in [('A',a,'base','v0.1'),('A',a,'new','v0.3'),('B',b,'base','v0.1'),('B',b,'first','v0.3'),('B',b,'new','v0.3.1')]:
        folder=folder/('eval_'+arm)
        games=list(rows(folder,'games.csv'))
        games.sort(key=gid)
        assert [gid(r) for r in games]==[(c,s) for c in range(38) for s in range(2)]
        stats[tag,label]=games
        def total(k):return sum(int(r[k]) for r in games)
        w=Counter(r['outcome'] for r in games)
        series.append(f"|{tag}|{label}|{w['W']}|{w['L']}|{w['D']}|{w['W']/76:.2%}|{total('frames'):,}|{max(int(r['peak']) for r in games)}|")
        picks=list(rows(folder,'decisions-*.csv'))
        assert total('choices')==len(picks)
        cnt=Counter(r['option'] for r in picks)
        exposure[tag+'_'+label]=cnt
        meta=[json.loads(r['prior']) for r in picks]
        caps=sum(g.get('capped',False) for g in meta)
        assert all(g.get('lam',0)*g.get('risk',0)<.040001 for g in meta)
        decisions.append(f"|{tag} {label}|{len(picks):,}|{cnt['sweep']}|"+'|'.join(str(total(n)) for n in 'wake jump_route nor delay tenzui casts matrix observed adjusted diverged'.split())+f"|{caps}|")
    assert not set(r['opening'] for r in stats['A','v0.1'])&set(r['opening'] for r in stats['B','v0.1'])
    write(dest/'actions.csv','action '+' '.join(exposure),([name]+[cnt[name] for cnt in exposure.values()] for name in NAMES))
    comparisons=[]
    for tag,old,new in [('A','v0.1','v0.3'),('B','v0.1','v0.3'),('B','v0.1','v0.3.1'),('B','v0.3','v0.3.1')]:
        delta=[]
        for x,y in zip(stats[tag,old],stats[tag,new]):
            assert all(x[k]==y[k] for k in 'opening lag seed side cpu'.split())
            c,s=gid(x)
            d=int(y['outcome']=='W')-int(x['outcome']=='W')
            delta.append(d)
            pairs.append([tag,old,new,c,roster[c],s,x['lag'],x['seed'],x['opening'],x['outcome'],y['outcome'],d,x['own'],x['foe'],y['own'],y['foe']])
        plus,minus=delta.count(1),delta.count(-1)
        n=plus+minus
        p=min(1,2*sum(math.comb(n,k) for k in range(min(plus,minus)+1))/2**n)
        clusters=np.reshape(delta,(38,2)).mean(1)
        lo,hi=np.percentile(np.random.default_rng(981604).choice(clusters,(10000,38)).mean(1)*100,[2.5,97.5])
        comparisons.append(f"|{tag} {new} − {old}|{plus}|{minus}|{np.mean(delta)*100:+.2f}|[{lo:+.2f}, {hi:+.2f}]|{p:.4f}|")
    write(dest/'paired.csv','batch before after cpu opponent side lag seed opening original result win_difference own_before foe_before own_after foe_after',pairs)
    audit=list(rows(b,'audit/outcomes.csv'))
    assert len(audit)==sum(exposure['B_v0.3.1'].values())
    proof=list(rows(b,'proof/wake.csv'))
    assert len(proof)==152
    sweep=[r for r in audit if r['action']=='sweep']
    reasons=Counter(r['sweep_result'] for r in sweep)
    wake=[r for r in audit if r['action'].startswith('wake_')]
    assert reasons['wake']==len(wake)
    act_groups=[]
    for group in ['sweep','wake_','link_','jc_','nor_','poke','throw']:
        g=[r for r in audit if r['action'].startswith(group)]
        dealt,taken=[sum(int(r[k]) for r in g) for k in ('dealt','taken')]
        act_groups.append(f"|{group}|{len(g)}|{dealt}|{taken}|{dealt-taken:+d}|")
    events=list(rows(b,'eval_new/events-*.csv'))
    showcase=[r for r in events if gid(r)==(1,0) and int(r['frame'])>=1390]
    assert [(int(r['frame']),int(r['foe'])) for r in showcase if int(r['combo'])==13]==[(1598,5)]
    assert showcase[-1]['foe']=='0' and int(showcase[-1]['own'])==63
    assert sum(int(r['damage']) for r in showcase if 1505<=int(r['frame'])<=1598)==25
    write(dest/'benimaru.csv',' '.join(showcase[0]),[r.values() for r in showcase])
    casts=[r for r in events if int(r['spent'])]
    follow=[r for r in events if r['act']=='178' and int(r['damage']) and int(r['combo'])>=2]
    examples=[]
    for r in follow:
        if r['option']!='link_2A_direct':continue
        seq=[x for x in events if gid(r)==gid(x) and r['choice_frame']==x['choice_frame'] and int(x['damage'])]
        assert [int(x['act']) for x in seq]==[122,88,178]
        examples.append(f"|{roster[gid(r)[0]]}（神樂 P{gid(r)[1]+1}）|"+'|'.join(f"F{x['frame']} 扣 {x['damage']}" for x in seq)+f"|{sum(int(x['damage']) for x in seq)}|")
    matrix=[]
    for k,t in book.tables.items():
        p='、'.join(f"{n} {v:.2%}" for n,v in zip(t['actions'],t['p']) if v>.00001)
        matrix.append(f"|{k}|{len(t['actions'])} × {len(t['columns'])}|{p}|{(t['value']-.5)*208:+.2f}|")
    def lines(items):return '\n'.join(items)
    template=(HERE/'report_template.md').read_text(encoding='utf8')
    content=template.format(training=lines(train),series=lines(series),comparisons=lines(comparisons),
        decisions=lines(decisions),examples=lines(examples),matrix=lines(matrix),groups=lines(act_groups),
        params=sum(p.numel() for p in net.parameters()),cells=len(cells),frames=sum(int(r['frames']) for r in branches),
        gap=max(t['gap'] for t in book.tables.values()),casts=len(casts),confirmed=len(follow),
        wake=len(wake),proof=len(proof),previous=len(frozen),reasons=reasons,
        training_exposure=sum(any(exposure[ver+'_'+part][n] for ver in ('v0.3','v0.3.1') for part in ('cpu','drill')) for n in NAMES))
    with (dest/'summary.md').open('x',encoding='utf8') as f:f.write(content)
    for name in [a,b]:
        assert digest(name/'games.json')==digest(a/'games.json')
    files=[p for root in (a,b,HERE) for p in root.rglob('*') if p.is_file() and p.suffix in ('.csv','.pt','.json','.py','.md') and p.name!='sha256.json']
    with (dest/'sha256.json').open('x') as f:json.dump({str(p.relative_to(ROOT)):digest(p) for p in sorted(files)},f,indent=1)
    print('verified',len(frozen),'historical files,',len(files),'new files')
if __name__=='__main__':analyze(ROOT/'runs/v03',ROOT/'runs/v031',ROOT/'runs/v031'/sys.argv[1])
