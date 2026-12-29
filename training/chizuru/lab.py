"""Independent Chizuru environment. Menu snapshots are read-only; no policy imports."""
import ctypes as ct
from pathlib import Path
import os, sys, json, hashlib, tempfile

ROOT = Path(__file__).resolve().parent
LAB = Path(os.environ.get('KOF98_LAB', 'F:/Source/KOF98-Vision-Lab'))
POOL = Path(os.environ.get('KOF98_AES_POOL', ROOT.parents[1]/'experiments/daimon_meter_cross/ppo10_v1/v1_5/pool'))
HOME_DLL = Path(os.environ.get('KOF98_AES_DLL', Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll'))
MANIFEST = Path(os.environ.get('KOF98_RUNTIME_MANIFEST', 'F:/Source/qneogeo-ppo-review/runs/cpu8_kyo/setup/manifest.json'))
sys.path.append(str(LAB/'training'))
from fbneo_client import FbneoClient

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def word(r, i):
    return r[i] | (r[i+1] << 8)

def signed(r, i):
    return (word(r,i)^32768)-32768

def hp(r, base):
    n = r[base+0x138]
    return 0 if n>=128 else n+1

def flip(pad):
    return (pad & ~192) | ((pad & 64)<<1) | ((pad & 128)>>1)

def mask(cmd):
    raw = 0
    for s in cmd:
        raw |= {'1':96,'2':32,'3':160,'4':64,'5':0,'6':128,'7':80,'8':16,'9':144,
                'A':1,'B':256,'C':2,'D':512}[s]
    return raw

class Match:
    def __init__(self,video=False):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        conf=json.loads(MANIFEST.read_bytes())
        assert conf['difficulty']==8
        for k in ('core','rom','level8_menu_evidence'):
            assert digest(conf[k]['path']) == conf[k]['sha256']
        self.c=FbneoClient(HOME_DLL,conf['core']['path'],conf['rom']['path'],conf['system_dir'],self.dir,capture_video=video)
        for name in ('kof_env_set_p2_random_ai','kof_env_set_p2_action_ai'):
            toggle=getattr(self.c._dll,name)
            toggle.argtypes=[ct.c_void_p,ct.c_int]
            toggle(self.c._handle,0)
        fn=ct.CDLL(conf['core']['path']).retro_get_memory_data
        fn.restype,fn.argtypes=ct.c_void_p,[ct.c_uint]
        addr=fn(2)
        assert addr
        self.r=(ct.c_ubyte*65536).from_address(addr)
        assert bytes(self.r)==self.c.ram()

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.c.close()
        self.tmp.cleanup()

    def opening(self,cpu,side=0,lag=150):
        """Load the AES Level 8 pool at selection. Only set roster slots before the intro."""
        self.side=side
        self.me=0x8100+512*side
        self.them=0x8300-512*side
        r=self.r
        self.c.load(POOL/f'{side}-{lag}.state')
        for pos in (0xa84e,0xa84f,0xa851):r[pos]=cpu if side else 15
        for pos in (0xa85e,0xa860,0xa861):r[pos]=15 if side else cpu
        r[0xa85b]=r[0xa86a]=0
        for i in range(1350):
            self.c.step(0,0)
            if r[0xa83b]==0x60 and 0<r[0xa83a]<70:break
        else:raise RuntimeError('round did not start')
        self.check(cpu)

    def check(self,cpu):
        r,a,b=self.r,self.me,self.them
        obs=(r[a+112],r[b+112],r[a+0x171],r[b+0x171],hp(r,a),hp(r,b),r[a+0x1d7],r[b+0x1d7])
        assert obs==(15,cpu,self.side,129-self.side,104,104,0,0),obs

    def face(self):
        return signed(self.r,self.me+24)<signed(self.r,self.them+24)

    def gap(self):
        return abs(signed(self.r,self.me+24)-signed(self.r,self.them+24))

    def step(self,pad,other=0):
        if self.side:self.c.step(other,pad)
        else:self.c.step(pad,other)

    def sample(self):
        r,a,b=self.r,self.me,self.them
        return (hp(r,a),hp(r,b),word(r,a+114),word(r,b+114),self.gap(),
                bcd(r[b+0x1b1]),r[a+0x1e2],r[a+0x125],r[a+0xe2]&96)

    def dummy(self,cpu=2,side=0,gap=31,stock=0,lag=150):
        """Practice fixture only: enable both pads, set initial stock, walk to contact."""
        self.opening(cpu,side,lag)
        self.r[self.them+0x171]=1-side
        for _ in range(65):self.step(0)
        for _ in range(75):
            if self.gap()<=gap:break
            self.step(128 if self.face() else 64)
        for _ in range(16):self.step(0)
        self.r[self.me+0x1e2]=stock
        assert self.sample()[:2]==(104,104)

def bcd(n):
    return 10*(n>>4)+(n&15)
