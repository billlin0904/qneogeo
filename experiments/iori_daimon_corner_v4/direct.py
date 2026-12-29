"""v4 entry point. Default mode is one headless adaptive check, never autoplay."""
from pathlib import Path
import contextlib, json, os, subprocess, sys
HERE=Path(__file__).resolve().parent
V3=HERE.parent/'iori_daimon_corner_v3'
V2=HERE.parent/'iori_daimon_corner_v2'
sys.path[:0]=[str(V2),str(HERE.parent/'daimon_meter_cross/ppo10_v1/v1_5/v21')]
import series as base

class Player(base.Iori):
    def __init__(self,path,seed):
        path.mkdir()
        env=os.environ.copy()
        env.pop('PYTHONPATH',None)
        env['PYTHONUTF8']='1'
        self.log=(path/'worker.log').open('xb')
        self.p=subprocess.Popen([sys.executable,'-B','-u',str(HERE/'ab_worker.py'),str(path),str(seed)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,cwd=path,env=env,
            creationflags=subprocess.CREATE_NO_WINDOW)

def freeze():
    data=previous()
    data.update(variant='ab_exit_v4')
    assert base.digest(V3/'final_fit.csv')==json.loads((V3/'tables/policy.json').read_bytes())['source']
    for p in ('corner_ab.py','escapes.py','tables/policy.json','final_fit.csv'):
        data['v3/'+p]=base.digest(V3/p)
    for p in ('exit_guard.py','ab_worker.py','direct.py'):
        data[p]=base.digest(HERE/p)
    return data

class Screen(base.WallScreen):
    def writerow(self,row):
        # Display v3 AB choices even when no v2 wall cue has occurred.
        if row[5].startswith('ab_') and not self.count:
            with (self.path/f'r{self.n:02}'/'bayes.jsonl').open('rb') as f:
                f.seek(self.position)
                for line in f:
                    item=json.loads(line)
                    self.observations=item['seen']
                    if item['event']=='choose':
                        self.lastwall=item
                        self.count+=1
                self.position=f.tell()
        super().writerow(row)

    def text(self,s,x,y,size=20,ink=base.CREAM,right=False):
        if y==9 and x==20:
            return base.Show.text(self,'大門五郎   /   專屬打法      vs      八神庵   /   滾後反擊 v4',x,y,size,ink,right)
        super().text(s,x,y,size,ink,right)

def single(c,r,net,neutral,dest,n):
    src=V2/'show10'
    plan=json.loads((src/'schedule.json').read_bytes())[n-1]
    path=src/f"{plan['lag']}.state"
    assert base.digest(path)==plan['state']
    c.load(path)
    base.e.native(c)
    work=dest/f'r{n:02}'
    with contextlib.closing(Player(work,plan['iori_seed'])) as worker:
        worker.ready()
        with (work/'frames.csv').open('x',newline='') as stream:
            result=base.duel(c,r,net,neutral,dest,plan['ix'],worker,base.Writer(n,stream))
        result['game']=n
        assert all(result[k]==plan[k] for k in ['lag','iori_seed','daimon_seed'])
        base.tally(dest,result)

if __name__=='__main__':
    previous=base.freeze
    base.WallPlayer=Player
    base.WallScreen=Screen
    base.freeze=freeze
    base.NOTES.update(jumpC='避投跳 C',rollC='前 AB 換邊',gc10='取消 AB +10',gc11='取消 AB +11',hold='續守')
    base.NOTICE.update(ab_step='滾後微步確反',ab_forward='前 AB 換邊',ab_cancel='防禦取消 AB',ab_closeC='換邊近 C',
                       ab_6A='確認前 A',ab_rekka='重葵花',ab_jumpC='避投跳 C',ab_punish='換邊抓收招　近 C',ab_stay='滾後地面防守')
    assert len(sys.argv)==4 and sys.argv[2] in ('check','show')
    if sys.argv[2]=='check':
        assert 1<=int(sys.argv[3])<=10
        base.live=single
    base.main(HERE/sys.argv[1],'show',int(sys.argv[3]))
