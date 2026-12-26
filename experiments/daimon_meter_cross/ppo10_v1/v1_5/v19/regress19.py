"""Replay the real boss attack openings with a fresh live controller in both arms."""
from engine18 import *
from live19 import Live as Updated
B19=Path(__file__).resolve().parent
def run(c,r,net,neutral):
    work=ARM17/'logs'/'overhead'
    with (work/'fork.csv').open() as f: samples=[z for z in csv.DictReader(f) if z['response']=='actual' and z['act'] in ('159','115')]
    assert len(samples)==6
    with (B19/'results'/'omega.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('frame act branch hp0 hp1 damage blocks hurt switch'.split())
        for z in samples:
            start=int(z['start']);act=int(z['act'])
            for player in (Live,Updated):
                c.load(work/f'{start}.state')
                e=Arena(c);ram=bytearray(65536)
                def sync():
                    ram[:]=bytes(r)
                    ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
                    e.p,e.d=fighters(ram);e.r=ram
                sync()
                assert e.p.animation==act and e.p.character==36 and e.r[0x82d7]==1
                e.hist=collections.deque([e.frame(0)]*40,maxlen=40)
                e.prev=False;e.block=e.tries=e.capture=e.damage=e.taken=e.hit=e.chip=e.f=e.delay=0;e.enemy='guard'
                bot=player(net,9823+int(z['game']),Belief(36));game=Neutral();game.pending=None;game.samples=None
                rng=random.Random(9823+int(z['game']))
                def decide():return game.choose(neutral,e,rng,bot.events)
                h=read_life(r)[1];sw=0;hit=0;blocks=0
                for j in range(1,int(z['end'])-start+1):
                    s=face(e.p,e.d);prev=r[0x8225]
                    game.observe(e,bot.events)
                    key=bot.pad(e,decide) or 0
                    if bot.action=='guard18_high' and not sw:sw=start+j
                    c.step(key,0);sync();e.hist.append(e.frame(orient(key,s)))
                    if 0<r[0x8225]<128 and (prev>=128 or r[0x8225]>prev):
                        hit+=int(r[0x81e2]&96==96)
                        blocks+=int(r[0x81e2]&96==32)
                    if e.p.animation!=act:break
                loss=h-read_life(r)[1]
                record=[start,act,'v17' if player is Live else 'v19',h,h-loss,loss,blocks,hit,sw]
                print('TEST',*record,flush=True);w.writerow(record)
                if player is Updated:assert loss==hit==0 and blocks==(2 if act==159 else 1),record
                else:assert loss==int(z['damage']),record
if __name__=='__main__':launch(run)

