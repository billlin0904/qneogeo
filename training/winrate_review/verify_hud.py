"""Replay-only checks for the new HUD. No screen, audio output, or controller edits."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import play


def verify_chizuru(out):
    play.chizuru(True)
    import single_live as live
    from reach_c import ReachDriver
    source=live.ROOT/'runs/aes-v03r-20261227-195515-785287'
    cfg=json.loads((source/'manifest.json').read_bytes())
    live.torch.set_num_threads(1)
    live.cv2.setNumThreads(1)
    net, book=live.load(live.MODEL)
    live.enable(book)
    class Recorder:
        version=cfg['version']
        n=0
        def present(self,img):
            self.n+=1
            assert img.shape==(720,1280,3)
            if self.n==35172:
                assert live.cv2.imwrite(str(out/'chizuru.png'),img[:,960:])
    rec=Recorder()
    with tempfile.TemporaryDirectory() as td, live.Match(True) as m,patch.object(live.pg.event,'get',return_value=[]):
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(cfg['intro']):
            m.step(0)
        dest=Path(td)
        live.play(m,net,book,dest,rec,SimpleNamespace(pcm=bytearray()),cfg['avoid_first_mirror'],ReachDriver)
        assert rec.n==35915
        for name in ('frames.csv','results.json','decisions.jsonl'):
            original=(source/name).read_bytes()
            assert original==(dest/name).read_bytes(),name
            print(name,hashlib.sha256(original).hexdigest())
        contacts=Path(__file__).resolve().parent/'reports/chizuru/audit/contacts.csv'
        if contacts.exists():
            assert contacts.read_text(encoding='utf-8-sig')==(dest/'contacts.csv').read_text(encoding='utf8')
            print('PASS live vs replay contacts')
        print('PASS',rec.n,'frames')


def verify_duel(out):
    cls=play.duel(True)
    import live5
    from rate_strip import History
    from fight_review import estimate
    pg=live5.base.pg
    view=cls.__new__(cls)
    screen=pg.Surface((366,197))
    prev=0
    count=0
    with (play.V5/'show10/frames.csv').open() as f:
        for row in csv.DictReader(f):
            game=int(row['round'])
            if game!=prev:
                view.trend=History()
                prev=game
            view.row={k:int(row[k]) for k in ('frame','daimon_hp','iori_hp','gap')}
            a,b=int(row['daimon_hp']),int(row['iori_hp'])
            view.end=not min(a,b)
            view.header(screen,0,None,game,None,[1,1,0],10)
            assert view.trend.raw==estimate(a,b)
            if game==3 and int(row['frame']) in (1306,1454):
                pg.image.save(screen,str(out/('duel-'+row['frame']+'.png')))
            count+=1
            if game==3 and int(row['frame'])==1454:
                break
    assert count==8015
    print('PASS',count,'frames')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['chizuru','duel'])
    cli.add_argument('out',type=Path)
    args=cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    (verify_chizuru if args.mode=='chizuru' else verify_duel)(args.out)
