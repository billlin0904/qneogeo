"""Offline only. Verify R3 against the saved v5 pads and fork the landing check in memory."""
from pathlib import Path
import csv, json, sys, tempfile, struct, subprocess

HERE = Path(__file__).resolve().parent
V5 = HERE.parents[1]/'experiments/iori_daimon_neutral_v5'
RUN = V5/'show10'
sys.path.insert(0, str(V5))


def worker(path, variant):
    import p2
    original = p2.NativeIori.__init__
    log = (path/'landing.jsonl').open('x', encoding='utf8')
    current = [0]
    choose = p2.NativeIori.choose
    def frame(player, ram, t):
        current[0] = t
        return choose(player, ram, t)
    def init(player, *args):
        original(player, *args)
        from iori_zoning import CornerYuriOri
        old = CornerYuriOri.pad
        def pad(self, t, i, d, busy, closing):
            f = current[0]
            floor = getattr(self, 'floor', None)
            # Only change a diagnostic copy of the controller, never the game RAM.
            if (variant == 'landing' and f >= 1307 and self.started is not None
                and self.hit and i.animation == 184 and i.y == d.y and abs(i.y-floor) <= 3):
                self.floor = i.y
            button = old(self,t,i,d,busy,closing)
            if 1260 <= f <= 1327:
                print(json.dumps(dict(frame=f, started=self.started, hit=self.hit, floor=getattr(self,'floor',None),
                        y=i.y, opp_y=d.y, gap=abs(i.x-d.x), act=i.animation, close=self.start_close, pad=button)),file=log,flush=True)
            return button
        CornerYuriOri.pad = pad
    p2.NativeIori.__init__ = init
    p2.NativeIori.choose = frame
    try:
        p2.main(path,29123,1)
    finally:
        log.close()


def run(out):
    from states import ref, fb, life
    tape = {int(z['frame']):z for z in ref.rows(RUN/'frames.csv') if z['round']=='3'}
    conf=ref.read(ref.MANIFEST)
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as td, ref.FbneoClient(ref.DLL,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td,capture_video=True) as c:
        for variant in ('original','landing'):
            path = out/variant
            path.mkdir()
            c.load(RUN/'142.state')
            with (path/'worker.log').open('xb') as log, (path/'trace.csv').open('x',newline='') as stream:
                w=csv.writer(stream)
                w.writerow('frame daimon_pad iori_pad proposal rule d_act i_act d_hp i_hp hits'.split())
                proc=subprocess.Popen([sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),'worker',str(path),variant],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,cwd=path)
                try:
                    assert proc.stdout.read(5)==b'READY'
                    for f in range(1,1490):
                        pic = c.video_frame() if f>1 else None
                        head=struct.pack('<HHH',pic.width,pic.height,pic.pitch) if pic else bytes(6)
                        proc.stdin.write(head+c.ram()+(pic.data if pic else b''))
                        proc.stdin.flush()
                        key,raw,rule=struct.unpack('<HH16s',proc.stdout.read(20))
                        z=tape[f]
                        a=int(z['daimon_pad'])
                        c.step(a,key)
                        r=c.ram()
                        d,i=fb.fighters(r)
                        w.writerow([f,a,key,raw,rule.rstrip(b'\0').decode(),d.animation,i.animation,life(d),life(i),r[0x82b1]])
                        if variant=='original' or f<=1312:
                            assert (key,raw,d.x,i.x,d.animation,i.animation,life(d),life(i))==tuple(int(z[k]) for k in
                              'iori_pad original_pad daimon_x iori_x daimon_act iori_act daimon_hp iori_hp'.split()),f
                        if f==1311 and variant=='original':
                            c.save(Path(td)/'1311.state')
                finally:
                    proc.stdin.close()
                    assert proc.wait(30)==0
        with (out/'timing.csv').open('x',newline='') as result:
            w=csv.writer(result)
            w.writerow('daimon iori press_frame hit_frame combo d_hp'.split())
            for guard in (0,128,160):
                for key in (2,33,288):
                    for start in range(1312,1327):
                        c.load(Path(td)/'1311.state')
                        for t in range(1312,1346):
                            c.step(guard or int(tape[t]['daimon_pad']),key if start<=t<start+4 else 0)
                            r=c.ram()
                            if r[0x82b1]>=2:
                                w.writerow([guard,key,start,t,r[0x82b1],life(fb.fighters(r)[0])])
                                break
                        else:
                            w.writerow([guard,key,start,'','',''])


if __name__ == '__main__':
    if sys.argv[1]=='worker':
        worker(Path(sys.argv[2]),sys.argv[3])
    else:
        run(Path(sys.argv[1]).resolve())
