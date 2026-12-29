"""Default match entry points with automatic review. Old hashed launchers stay reproducible."""
import argparse
import datetime
import os
from pathlib import Path
import runpy
import sys

from fight_review import report

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]/'experiments'
V5 = EXP/'iori_daimon_neutral_v5'
V21 = EXP/'daimon_meter_cross/ppo10_v1/v1_5/v21'
ENV = Path('F:/Source/KOF98-Vision-Lab/training/daimon/neutral_nash')


def setup_daimon():
    aes = Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_run'
    paths=[V21.parent/f'v{k}' for k in range(21,16,-1)]+[
        V21.parents[1]/'terminal_v1',V21.parents[1]/'explore',aes,V21.parents[2],ENV,ENV.parent/'neutral_ab',ENV.parent/'neutral_v2']
    sys.path[:0]=list(map(str,paths))
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[key]='1'


def duel(check):
    setup_daimon()
    sys.path.insert(0,str(V5))
    import live5 as v5
    from rate_strip import History
    base=v5.base

    class ReviewedView(v5.View):
        def start(self,n,prefetch):
            super().start(n,prefetch)
            self.trend=History()
            self.hud.winrate_header=self.header

        def header(self,screen,x,model,n,phase,score,total):
            z=self.row
            if self.trend.f!=z['frame']:
                self.trend.update(z['frame'],z['daimon_hp'],z['iori_hp'],self.end)
            strip=self.trend.render(True,wins=score[1],losses=score[0],gap=z['gap'],game=n)
            screen.blit(base.pg.image.frombuffer(strip.tobytes(),(366,197),'RGB'),(x,0))

    def freeze():
        src=v5.freeze()
        src.update({'review/'+k:base.digest(HERE/k) for k in ('play.py','fight_review.py','rate_strip.py','turning_points.py','review.html')})
        return src

    v5.match.Live=v5.P1
    v5.P1.start=v5.P2.start=1
    base.freeze=freeze
    base.duel=v5.paired_duel
    base.WallPlayer=v5.P2
    base.WallScreen=ReviewedView
    v5.messages()
    if check:
        assert base.freeze()['variant']=='space_v5'
        return ReviewedView
    dest=V5/datetime.datetime.now().strftime('review-%Y%m%d-%H%M%S-%f')
    try:
        base.main(dest,'show',140)
    finally:
        if (dest/'results.json').exists():
            report(dest)


def daimon(human,rounds,check):
    setup_daimon()
    os.chdir(ENV)
    script=V21/('human21.py' if human else 'play21.py')
    sys.argv=[str(script)]+(['--rounds',str(rounds)] if human else [])
    if check:
        from freeze21 import check as frozen
        frozen()
        compile(script.read_text(encoding='utf8'),str(script),'exec')
        return
    parent=V21/'human' if human else V21
    pattern='*/round-01.csv' if human else 'sound-*/frames.csv'
    before=set(parent.glob(pattern))
    try:
        runpy.run_path(str(script),run_name='__main__')
    finally:
        files=set(parent.glob(pattern))-before
        if len(files)==1:
            folder=files.pop().parent
            report(folder)
        else:
            print('No unique new Daimon session. No reports written.',files)


def iori(rounds,check):
    if sys.version_info[:2]==(3,10):
        sys.path.append(str(Path.home()/'AppData/Local/Programs/Python/Python310/Lib/site-packages'))
    sys.path.insert(0,str(EXP/'ordinary_knockdown_gate_v3'))
    import play20
    from play_ab_c import RollCRuntime
    from play_live_lex import main
    if check:
        return
    rt=RollCRuntime()
    rt.rounds=rounds
    sys.argv[1:]=['--v4','--stage3','--hud','--rounds',str(rounds),'--output-dir',str(rt.root/'series')]
    try:
        main(global_runtime=rt)
    finally:
        rt.close()
        play20.pygame.quit()
        path=getattr(rt,'series',None)
        if path and list(path.glob('round-*-contact.csv')):
            report(rt.root, path/'winrate',series=path.name)


def chizuru(check):
    sys.path.insert(0,str(HERE.parent/'chizuru/v03'))
    import single_live as live
    if check:
        live.load(live.MODEL)
        return
    sys.argv[1:]=['--avoid-first-mirror','--guard-game']
    live.main()


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['duel','chizuru','daimon','human-daimon','iori'])
    cli.add_argument('--rounds',type=int,default=10)
    cli.add_argument('--check',action='store_true',help='Verify dependencies without playing.')
    args=cli.parse_args()
    if args.rounds<1:
        cli.error('rounds must be positive')
    if args.mode=='duel':
        duel(args.check)
    elif args.mode=='chizuru':
        chizuru(args.check)
    elif args.mode=='iori':
        iori(args.rounds,args.check)
    else:
        daimon(args.mode=='human-daimon',args.rounds,args.check)
    if args.check:
        print('READY',args.mode)
