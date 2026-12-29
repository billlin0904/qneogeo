"""Replay a native team log. Inspect guard contacts from P1 and branch offline."""
import sys,json,csv
from pathlib import Path
from itertools import groupby
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'chizuru'))
from lab import Match,mask,flip,word,signed

def inputs(src):
    g=json.loads((src/'results.json').read_bytes())
    meta=json.loads((src/'manifest.json').read_bytes())
    with (src/'frames.csv').open(encoding='utf8') as f:
        r=[None]+[{k:(int(v) if v and k!='action' else v) for k,v in row.items()} for row in csv.DictReader(f)]
    return meta,g,r

def measure(m):
    r=m.r
    def side(base):
        return dict(stop=r[base+0x125],flag=r[base+0xe2]&96,x=signed(r,base+24),y=signed(r,base+38),rc=signed(r,base+0xd2),
                    routine=hex(word(r,base)*65536+word(r,base+2)))
    u,v=side(m.me),side(m.them)
    hits=r[m.me+0x1b1]
    guard=u['routine'] in ('0x1d130','0x1d154') and u['flag']==32 and 0<u['stop']<128
    return guard,hits,u,v

def replay(m,meta,rows):
    m.side,m.me,m.them=0,0x8100,0x8300
    for i in range(meta["intro"]): m.step(0)
    for z in rows[1:]:
        m.step(z['p1'])
        if z['round_frame']:
            assert m.sample()[:7]==tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')),z['frame']
            yield z

def record(src,out):
    meta,g,rows=inputs(src)
    out.mkdir(exist_ok=True,parents=True)
    with Match(False) as m,(out/'observed.csv').open('w',encoding='utf8',newline='') as f:
        writer=None
        last=False
        for z in replay(m,meta,rows):
            guard,hits,mine,theirs=measure(m)
            contact=guard and not last
            last=guard
            z.update(contact=int(contact),freeze=int(guard),taken=hits)
            for pre,u in [("i",mine),("o",theirs)]:
                z.update({pre+k:v for k,v in u.items()})
            if writer is None:
                writer=csv.DictWriter(f,fieldnames=list(z));writer.writeheader()
            writer.writerow(z)
    for game in g:
        n=game['round']
        R=rows[game['first']:game['end']+1]
        print(n,'blocks',[(r['round_frame'],r['opp_act'],r['gap']) for r in R if r['contact']])
        print('attacks',[(group,len(list(v))) for group,v in groupby([r['opp_act'] for r in R],lambda a:a) if 80<=group<=239] if n in (4,5) else '')

def trace(src,out):
    from controller import Iori
    meta,g,rows=inputs(src)
    def profile(frame,event,arg):
        if event=='return' and frame.f_code.co_name=='air_guard_player':
            (out/'player.txt').write_text(frame.f_locals['code'],encoding='utf8')
    with TemporaryDirectory() as temp,Match(True) as m,(out/'trace.jsonl').open('w',encoding='utf8') as f:
        sys.setprofile(profile)
        bot=Iori(Path(temp))
        sys.setprofile(None)
        bot.reset(1)
        m.side,m.me,m.them=0,0x8100,0x8300
        for i in range(meta['intro']):m.step(0)
        diff=0
        for z in rows[1:g[0]['end']+1]:
            if z['round_frame']:
                v=m.c.video_frame() if z['round_frame']>1 else None
                pad,tag=bot.key(bytes(m.r),v)
                obj=bot.p.bot.gi_frame.f_locals
                if z['round_frame']==1:
                    print({k:type(v).__name__ for k,v in obj.items()})
                info={k:v for k,v in obj.items() if v is None or isinstance(v,(int,str,float,bool))}
                info.update(f=z['round_frame'],got=pad,expected=z['p1'])
                if pad!=z['p1']:diff+=1
                print(json.dumps(info,default=str),file=f)
            m.step(z['p1'])
        print("mismatches",diff)
        bot.close()
if __name__=='__main__':
    src=Path(sys.argv[1]);out=ROOT/'reviews'/src.name
    globals()[sys.argv[2]](src,out)
