from chain import *
import arena
folder=Path(__file__).resolve().parent
labels=names+['ppo_2a','ppo_far_d','ppo_head','ppo_jump_d','ppo_fake']
seq=moves+[[33]*4+[0]*7,[512]*3+[0]*15,[162]*3+[0]*15,
 [0]*2+[144]*2+[0]*14+[512]*2+[0]*23,list(command('quake','C',1))+[0]*12]
attacks.update(idle=[0]*190, advance=[128]*80, retreat=[64]*30+[0]*70)
def draw_cfg(r):
    return (r.randint(1,6),r.choice([-1,1]),r.randrange(30,168,2),
        r.choice(['idle','advance','guard','low','jump','jc47','jump','jump_low','run_punch','punch','run_punch','walk_dp','fire','jab_low','retreat']),r.randrange(0,23))
class Spar(Chain):
    def step(self,a):
        s=face(self.p,self.d)
        self.tries+=int(a==4)
        old=self.block;gap=abs(self.p.x-self.d.x)
        for m in seq[a]:
            self.tick(orient(m,s))
            if self.capture or self.hit or self.damage:break
        if self.capture:
            for _ in range(160):self.tick(0)
        end=self.capture or self.hit or self.damage or self.f>=160
        reward=.28*(self.block-old)-.02+.002*(max(gap,60)-max(abs(self.p.x-self.d.x),60))
        if self.hit:reward-=2.5
        elif self.damage:reward+=2.1+min(self.damage,35)/65
        elif end:reward-=.75
        elif a>=4:reward-=.12
        stats=(self.f,self.tries,self.block,self.capture,self.damage,self.taken,self.hit,self.chip,*self.ev)
        return self.obs(),reward,stats if end else None
def worker(conn,i):
    with open(folder/f'worker{i}.log','wb') as log:
        os.dup2(log.fileno(),1);os.dup2(log.fileno(),2)
        with TemporaryDirectory() as tmp,client(tmp) as c:
            env=Spar(c)
            while True:
                req=conn.recv()
                if req is None:return
                if isinstance(req,tuple):conn.send(env.reset(req));continue
                a,reset=req
                h,r,end=env.step(a)
                conn.send((env.reset(reset) if end else h,r,end))
def workers(n):
    pipes=[]
    for i in range(n):
        a,b=mp.Pipe()
        mp.Process(target=worker,args=(b,i),daemon=True).start()
        pipes.append(a)
    return pipes

