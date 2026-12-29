"""One fresh recorded bout, using the frozen v4 vs v2.1 series drivers."""
from datetime import datetime
import json
from contextlib import closing
from pathlib import Path
import direct
from direct import base, HERE, Screen, Player

class SingleScreen(Screen):
    def text(self,s,x,y,size=20,ink=base.CREAM,right=False):
        if y==9 and right:
            s="單局對戰" if not self.end else self.outcome
        super().text(s,x,y,size,ink,right)

def once(c,r,net,neutral,dest,lag):
    old={base.digest(p) for src in (base.OLD,direct.V2,HERE,base.V.parent/'special')
             for p in src.glob('*/*.state') if (p.parent/'results.json').is_file()}
    base.opening(c,r,lag)
    snap=dest/f'{lag}.state'
    c.save(snap)
    sha=base.digest(snap)
    assert sha not in old
    ix=lag-119
    item=dict(game=1,lag=lag,ix=ix,state=sha,daimon_seed=9823+ix,iori_seed=29100+ix)
    base.save(dest/'schedule.json',[item])
    with closing(Player(dest/'r01',item['iori_seed'])) as worker,(dest/'frames.csv').open('x',newline='') as stream:
        worker.ready()
        screen=SingleScreen(c,r,dest,stream)
        try:
            base.pg.display.set_caption("KOF '98    /    DAIMON v2.1  vs  IORI v4    /    SINGLE    REC")
            for _ in range(4): c.step(0,0)
            assert screen.capture.sound and c._video is not None
            c.load(snap)
            base.e.native(c)
            screen.start(1,lambda:None)
            result=base.duel(c,r,net,neutral,dest,ix,worker,screen)
            assert result['specific']==screen.specific and result['throw']==screen.thrown
            result.update(game=1,video_first=screen.first,video_ko=screen.total)
            base.tally(dest,result)
            base.save(dest/'results.json',[result])
            for _ in range(180):
                c.step(0,0)
                screen.draw()
        finally:
            screen.finish()

if __name__=='__main__':
    direct.previous=base.freeze
    frozen=json.loads((HERE/'show10/source.json').read_bytes())
    def validate():
        src=direct.freeze()
        assert src==frozen
        src['live_one.py']=base.digest(Path(__file__))
        return src
    base.freeze=validate
    base.live=once
    base.NOTES.update(jumpC='避投跳 C',rollC='前 AB 換邊',gc10='取消 AB +10',gc11='取消 AB +11',hold='續守')
    base.NOTICE.update(ab_step='滾後微步確反',ab_forward='前 AB 換邊',ab_cancel='防禦取消 AB',ab_closeC='換邊近 C',
                       ab_6A='確認前 A',ab_rekka='重葵花',ab_jumpC='避投跳 C',ab_punish='換邊抓收招　近 C',ab_stay='滾後地面防守')
    dest=HERE/datetime.now().strftime('one-%Y%m%d-%H%M%S-%f')
    print('OUTPUT',dest,flush=True)
    base.main(dest,'show',160)
