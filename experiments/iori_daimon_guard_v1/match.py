"""P1 frozen v2.1 and P2 native Iori with reactive guard. One independent worker per round."""
from pathlib import Path
import sys,os,subprocess as sp,struct,hashlib,json,csv,collections,random,tempfile,contextlib
HERE=Path(__file__).resolve().parent
V=HERE.parent/'daimon_meter_cross/ppo10_v1/v1_5/v21'
from freeze21 import check
import engine18 as e
from live21 import Live
from neutral_game import lookup

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Iori:
    def __init__(self,path,seed):
        path.mkdir()
        env=os.environ.copy()
        env.pop('PYTHONPATH',None)
        env['PYTHONUTF8']='1'
        self.log=(path/'worker.log').open('xb')
        self.p=sp.Popen([sys.executable,'-B','-u',str(HERE/'worker.py'),str(path),str(seed),sys.argv[2]],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=self.log,cwd=path,env=env,creationflags=sp.CREATE_NO_WINDOW)
    def ready(self):
        if self.p.stdout.read(5)!=b'READY':raise RuntimeError('Cannot initialize Iori, see worker.log')
    def send(self,c,r,first=False,end=False):
        pic=None if first else c.video_frame()
        data=struct.pack('<HHH',pic.width,pic.height,pic.pitch) if pic else bytes(6)
        self.p.stdin.write(data+bytes(r)+(pic.data if pic else b''));self.p.stdin.flush()
        if end:
            assert self.p.stdout.read(4)==b'END!'
            return
        pad,raw,reason=struct.unpack('<HH16s',self.p.stdout.read(20))
        return pad,raw,reason.rstrip(b'\0').decode()
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(25)
        except sp.TimeoutExpired:
            self.p.kill();self.p.wait();raise
        finally:self.log.close()
        if self.p.returncode:raise RuntimeError('Iori worker failed')

def opening(c,r,lag):
    c.load(V.parent/f'pool/0-{lag}.state')
    for k in (0xa84e,0xa84f,0xa851):r[k]=2
    for k in (0xa85e,0xa860,0xa861):r[k]=27
    r[0xa85b]=r[0xa86a]=0
    for _ in range(1350):
        c.step(0,0)
        if r[0xa83b]==96 and 0<r[0xa83a]<70:break
    else:raise RuntimeError('intro')
    assert (r[0x8271],r[0x8471])==(0,129)
    r[0x8471]=1
    assert (r[0x8170],r[0x8370],r[0x8238],r[0x8438],r[0x82d7],r[0x84d7])==(2,27,103,103,0,0)

def duel(c,r,net,neutral,folder,n,iori,writer,limit=8500):
    seed=9823+n
    env=e.Arena(c)
    ram=bytearray(65536)
    def sync():
        ram[:]=bytes(r)
        ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
        env.p,env.d=e.fighters(ram);env.r=ram
    sync()
    env.hist=collections.deque([env.frame(0)]*40,maxlen=40)
    env.prev=False
    env.block=env.tries=env.capture=env.damage=env.taken=env.hit=env.chip=env.f=0
    env.delay=0;env.enemy='guard'
    game=e.Neutral();game.pending=None;game.samples=None
    rng=random.Random(seed);bot=Live(net,seed,e.Belief(0))
    def decide():return game.choose(neutral,env,rng,bot.events)
    d0=i0=104
    stats=collections.Counter()
    lastgrab=lastblock=False
    first='none'
    for f in range(1,limit+1):
        assert r[0x8471]==1 and r[0x8271]==0
        s=e.face(env.p,env.d);idx=len(bot.events)
        game.observe(env,bot.events)
        a=bot.pad(env,decide) or 0
        events=bot.events[idx:]
        if 'far14:27-0' in events:
            assert game.bands[2].m.tolist()==lookup()['specific']['27-0']['matrix']
            stats['specific']+=1
        b,raw,rule=iori.send(c,r,first=f==1)
        start_gap=abs(env.p.x-env.d.x)
        start_act=env.d.animation
        c.step(a,b)
        sync();env.hist.append(env.frame(e.orient(a,s)))
        d,i=e.read_life(ram)
        assert [d,i]==list(e.read_life(r))[::-1]
        da,ia=env.d.animation,env.p.animation
        # Use the victim's throw animation, not the attacker's input alone.
        grabbed=400<=ia<500
        routine=(r[0x8301]<<24)|(r[0x8300]<<16)|(r[0x8303]<<8)|r[0x8302]
        block=da==123 and routine in (0x1d130,0x1d154) and (r[0x83e2]&96)==32
        stats['jd_guard']+=int(block and not lastblock)
        stats['jd_loss']+=int(da==123)*(i0-i)
        stats['evade']+=int(rule=='evade')
        stats['ground']+=int(rule in ('step_down','ukemi','rush_grab','jab_block'))
        stats['throw']+=int(grabbed and not lastgrab)
        stats['tenchi']+=int(grabbed and not lastgrab and da==155)
        stats['throw_loss']+=int(grabbed)*(i0-i)
        if i<i0 and first=='none':first=f'F{f} ACT{da}'
        writer.writerow([n,f,a,b,raw,rule,bot.action,d,i,da,ia,env.d.x,env.p.x,abs(env.d.x-env.p.x),start_gap,start_act,
            d0-d,i0-i,int(block and not lastblock),int(grabbed and not lastgrab),r[0x82e2],r[0x84e2],r[0xa83b],str(events)])
        lastgrab,lastblock=grabbed,block
        d0,i0=d,i
        if min(d,i)==0 or r[0xa83a]==r[0xa83b]==0:
            iori.send(c,r,end=True)
            return dict(game=n,lag=119+n,daimon_seed=seed,iori_seed=29100+n,frames=f,daimon=d,iori=i,
                        result='W' if i>d else 'L' if i<d else 'D',first=first,**stats)
    raise RuntimeError('round unresolved')

@e.t.inference_mode()
def main(folder):
    check()
    e.t.set_num_threads(1)
    net=e.ChainPolicy()
    net.load_state_dict(e.t.load(e.out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval()
    neutral=e.load_new()
    conf=e.CONF
    for key in ('core','rom','runtime','level8_menu_evidence'):
        assert digest(Path(conf[key]['path']))==conf[key]['sha256']
    directory=Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll'
    with tempfile.TemporaryDirectory() as td,e.FbneoClient(directory,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td,capture_video=True) as c:
        e.native(c);r=e.memory(c)
        folder.mkdir()
        versions={str(p.name):digest(p) for p in (HERE/'guard.py',HERE/'match.py',HERE/'worker.py',V/'live21.py',V/'results/frozen.txt',V.parent/'special/iori_adapter.py')}
        versions['ground.py']=digest(HERE/'ground.py')
        versions['variant']=sys.argv[2]
        (folder/'source.json').write_text(json.dumps(versions,indent=2))
        for lag in range(120,130):
            if sys.argv[2]=='ground':
                import shutil
                source=HERE/'duel02'/f'{lag}.state'
                assert digest(source)==digest(shutil.copyfile(source,folder/source.name))
            else:
                opening(c,r,lag)
                c.save(folder/f'{lag}.state')
        results=[]
        with (folder/'frames.csv').open('x',newline='') as fh:
            w=csv.writer(fh)
            w.writerow('round frame daimon_pad iori_pad original_pad rule daimon_action daimon_hp iori_hp daimon_act iori_act daimon_x iori_x gap before_gap before_act dealt taken block grabbed daimon_meter iori_meter time_bcd events'.split())
            for n in range(1,11):
                c.load(folder/f'{119+n}.state');e.native(c)
                with contextlib.closing(Iori(folder/f'r{n:02}',29100+n)) as iori:
                    iori.ready()
                    result=duel(c,r,net,neutral,folder,n,iori,w)
                    results.append(result)
                    fh.flush()
                    (folder/f'r{n:02}'/'result.json').write_text(json.dumps(result,indent=2))
                    print('RESULT',result,flush=True)
        (folder/'results.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':
    assert len(sys.argv)==3 and sys.argv[2] in ('jump','ground')
    main(HERE/sys.argv[1])
