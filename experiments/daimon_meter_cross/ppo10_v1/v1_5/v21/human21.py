"""P1 human Kyo vs P2 v2.1 Daimon. Keep the original two-player runtime unchanged."""
from pathlib import Path
import shutil, hashlib, argparse
parser=argparse.ArgumentParser()
parser.add_argument('--rounds',type=int,default=10)
parser.add_argument('--test',action='store_true')
rounds19=parser.parse_args().rounds
if rounds19 < 1:parser.error('--rounds must be positive')
home19=Path(__file__).resolve().parent
template=Path('F:/Source/KOF98-Vision-Lab/training/daimon/neutral_nash/live.py')
source=template.read_text(encoding='utf8')
def swap(old,new):
    global source
    assert source.count(old)==1,old
    source=source.replace(old,new)

swap('from nash_live import Live,Belief','''from neutral_game import Neutral
from nash_live import Belief
from live21 import Live
from policy12 import load_new
from policy19 import load19
import nash_live,arsenal
assert nash_live.String is arsenal.String and Path(arsenal.__file__).resolve().parent==home19.parent/'v17'
''')
swap('    net.eval()',"""    net.eval()
    assert Live.__module__=='live21'
    neutral=load_new()
    modelhash=hashlib.sha256((home19.parent/'v19'/'timing19.pt').read_bytes()).hexdigest()
    assert modelhash=='1cc96ab33d28dbb0437426050a9cab740a47c54c4910ed745784e23f3024c185'
    load19()
    from policy20 import agent,bank
    agent();bank()
    game=Neutral()
    def act(shield):
        idx=len(shield.events)
        game.observe(env,shield.events)
        def decide():return game.choose(neutral,env,rng,shield.events)
        x=shield.pad(env,decide) or 0
        return x,shield.events[idx:]
    def extra(shield,events):
        b=game.bands[game.k]
        return [events,game.k,game.form,b.q.tolist(),b.pi.tolist(),b.total,shield.stock.b.q.tolist(),shield.stock.b.pi.tolist()]
""")
swap("            print(picture(c.video_frame())[0].get_size(),cam.rate,flush=True);return","""            belief=Belief();shield=Live(net,9824,belief);shield.pursuit=None
            for f in range(180):
                p,d=env.p,env.d
                x,ev=act(shield)
                c.step(0,x)
                env.p,env.d=fighters(ram)
                env.hist.append(env.frame(orient(x,face(p,d))))
                extra(shield,ev)
                _=shield.mix or shield.route or ''
            print('OK',Live.__module__,picture(c.video_frame())[0].get_size(),cam.rate,env.p.character,env.d.character,flush=True);return""")
swap('from hud import HUD,prob','''from hud import HUD as BaseHUD,prob
class HUD(BaseHUD):
    def winrate_header(self,screen,x,model,i,phase,score,total):
        return super().winrate_header(screen,x,model,i,phase,score,rounds19)
''')
swap('10 rounds',f'{rounds19} rounds')
swap(' / 10 局',f' / {rounds19} 局')
swap("if i<10 else 'done'","if i<rounds19 else 'done'")
swap("if i<10 else '    十局完成'","if i<rounds19 else f'    {rounds19} 局完成'")
swap("Path(__file__).resolve().parent/'live'/","home19/'human'/")
swap("        dest.mkdir(parents=True)","""        dest.mkdir(parents=True)
        shutil.copyfile(st,dest/'opening.state')
        (dest/'info.json').write_text(json.dumps(dict(p1='human Kyo',p2='Daimon v2.1',timing_sha256=modelhash,defense_sha256=hashlib.sha256((home19.parent/'v20'/'ppo20.pt').read_bytes()).hexdigest(),rounds=rounds19,seeds=list(range(9824,9824+rounds19)))))
        print(dest,flush=True)""")
swap("P2 Daimon Nash","P2 Daimon v2.1 Nash")
swap("大門五郎 AI Nash","大門五郎 AI v2.1")
swap("        while True:","        saved=False\n        while True:")
swap("shield=Live(net,9823+i,belief);f=0","shield=Live(net,9823+i,belief);f=0;shield.pursuit=None;game.pending=None;game.new.pending=None;game.old.pending=None;rng.seed(9823+i)")
swap("'x',newline=''","'x',newline='',encoding='utf8'")
swap("wake_choice win_prob'.split()","wake_choice win_prob events neutral_band neutral_form neutral_q neutral_pi neutral_n stock_q stock_pi'.split()")
a=source.index("                def decide():")
b=source.index("                y=human_pad(pad)",a)
source=source[:a]+"                x,events=act(shield)\n"+source[b:]
swap("shield.mix or shield.route or '',prob(hp)])","shield.mix or shield.route or '',prob(hp),*extra(shield,events)])")
swap("phase,score,shield.action,env.hist","phase,score,getattr(shield,'action','') or '等待開始',env.hist")
swap("            pg.display.flip()","            pg.display.flip()\n            if not saved:pg.image.save(screen,str(dest/'ready.png'));saved=True;status()")
exec(compile(source,str(template),'exec'))
