import os,ctypes as ct,struct,sys,json,time,uuid,threading,hashlib
from pathlib import Path
from types import SimpleNamespace
from contextlib import ExitStack
from start import home,bin,teamdir,run,finish
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
for x in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[x]='1'
sys.path.insert(0,str(teamdir))
import team as t,broadcast as bc,lab
from response_game import Policy
import numpy as np
from PIL import Image
K=ct.WinDLL('kernel32',use_last_error=True)
ptr,dword=ct.c_void_p,ct.c_uint32
K.CreateNamedPipeW.argtypes=[ct.c_wchar_p,dword,dword,dword,dword,dword,dword,ptr]
K.CreateNamedPipeW.restype=ptr
K.ConnectNamedPipe.argtypes=[ptr,ptr]
K.CloseHandle.argtypes=[ptr]
for fun in (K.ReadFile,K.WriteFile):fun.argtypes=[ptr,ptr,dword,ct.POINTER(dword),ptr]
class Pipe:
 def __init__(self,name,access):
  self.h=K.CreateNamedPipeW(name,access|0x80000,8,1,8192,524288,1000,None)
  if self.h==ptr(-1).value:raise ct.WinError(ct.get_last_error())
 def connect(self):
  if not K.ConnectNamedPipe(self.h,None) and ct.get_last_error()!=535:raise ct.WinError(ct.get_last_error())
 def get(self,n):
  b=bytearray(n);buf=(ct.c_char*n).from_buffer(b);i=0;got=dword()
  while i<n:
   if not K.ReadFile(self.h,ct.byref(buf,i),n-i,ct.byref(got),None) or not got.value:raise ct.WinError(ct.get_last_error())
   i+=got.value
  return b
 def send(self,key):
  a=struct.pack('<H',key);out=dword()
  if not K.WriteFile(self.h,a,2,ct.byref(out),None) or out.value!=2:raise ct.WinError(ct.get_last_error())
 def close(self):
  K.CloseHandle(self.h)
def png(path,b):
 assert len(b)==272395
 Image.frombytes('RGB',(304,224),bytes(b[11:]),'raw','XRGB').save(path)
class FC:
 gap=lab.Match.gap
 face=lab.Match.face
 sample=lab.Match.sample
 def __init__(self,d,delay,stack):
  self.r=bytearray(65536);self.c=self;self.side=0;self.me=0x8100;self.them=0x8300
  self.n=0;self.d=d;self.lasttime=time.monotonic()
  name=r'\\.\pipe\fc8'+uuid.uuid4().hex
  self.tx=Pipe(name+'K',2);self.rx=Pipe(name+'S',1)
  stack.callback(self.tx.close);stack.callback(self.rx.close)
  self.p=run(d/'runtime','local channel=[['+name+']]\nlocal delay='+str(delay)+'\n'+(home/'live.lua').read_text(),0x8f)
  stack.callback(finish,self.p)
  self.done=False
  def guard():
   while not self.done:
    time.sleep(.5)
    if self.done:break
    if self.p.poll() is not None or time.monotonic()-self.lasttime>40:
     print('emulator unavailable or no progress',self.n,self.p.poll(),flush=True)
     finish(self.p)
     if self.n==0:
      K.CancelIoEx.argtypes=[ptr,ptr]
      for pipe in (self.tx,self.rx):K.CancelIoEx(pipe.h,None)
     break
  threading.Thread(target=guard,daemon=True).start()
  self.rx.connect();self.tx.connect()
  assert self.rx.get(4)==b'RDY!'
  self.pic=None; self.need=False;self.fh=stack.enter_context((d/'p1.u16').open('xb'))
 def screen(self):
  if self.pic is None:
   self.tx.send(0xfe00);self.pic=self.rx.get(272395)
  return self.pic
 def video_frame(self):
  b=self.screen()
  p=np.frombuffer(b,dtype='>u4',offset=11).astype(np.uint32)
  rgb=(((p>>8)&0xf800)|((p>>5)&0x7e0)|((p>>3)&31)).astype('<u2')
  return SimpleNamespace(width=304,height=224,pitch=608,data=rgb.tobytes())
 def step(self,pad,other=0):
  pad=int(pad)
  assert other==0 and 0<=pad<1024
  self.tx.send(pad+(1024 if self.need else 0))
  self.fh.write(struct.pack('<H',pad))
  data=self.rx.get(65536)
  self.r[::2],self.r[1::2]=data[1::2],data[::2]
  self.pic=self.rx.get(272395) if self.need else None
  self.n+=1; self.lasttime=time.monotonic()
  if self.n%3000==0:
   self.fh.flush()
   print('FC',self.n,self.r[0x8170],self.r[0x8370],self.sample()[:2],round(self.n/(time.monotonic()-start),1),'fps',flush=True)
 def stop(self):
  self.tx.send(0xff00)
  for _ in range(80):
   if 'finished' in (self.d/'runtime/emu.log').read_text():self.done=True;return
   time.sleep(.04)
  raise RuntimeError('FC did not acknowledge')
class Team(t.Team):
 def enter(self,m,n):
  assert m.r[0x8471]==129
  super().enter(m,n)
  self.playing=True
  png(m.d/f'r{n:02}_start.png',m.screen())
 def step(self,m):
  m.need=self.who==27
  k,label=super().step(m)
  r=m.r
  if self.frame==200:png(m.d/f'r{self.round:02}_fight.png',m.screen())
  if not min(m.sample()[:2]) or r[0xa83b]==r[0xa83a]==0:
   m.need=False
   png(m.d/f'r{self.round:02}_end.png',m.screen())
  return k,label
def main():
 global start
 d=home/sys.argv[1];delay=int(sys.argv[2]); d.mkdir()
 t.cv2.setNumThreads(1);t.torch.set_num_threads(1)
 folder=Path('D:/CodexOutputs/kof98/team_level8/autoplay-1798581910213/test02b')
 policy=folder/'source/matrix.json'
 hashes=json.loads((folder/'protocol.json').read_bytes())['hashes']
 t.save(d/'manifest.json',dict(mode='Offline Fightcade FBNeo AES TEAM PLAY',delay=delay,order=t.ORDER,seed=t.SEED,bios='8f',exe=t.digest(bin/'fcadefbneo.exe'),same_files={k:t.digest(policy if k=='matrix.json' else teamdir/k)==v for k,v in hashes.items()},source={i:t.digest(home/i) for i in ('start.py','bridge.py','live.lua','inputs.lua')}))
 with ExitStack() as stack:
  team=Team(d,stack)
  team.adapt=Policy(policy,stack.enter_context((d/'choices.jsonl').open('x',encoding='utf8',buffering=1)))
  print('Controllers ready',flush=True)
  start=time.monotonic()
  m=FC(d,delay,stack)
  print('Offline channel ready',flush=True)
  with (d/'frames.csv').open('x',newline='',encoding='utf8') as log:result=bc.match(d,m,team,None,log,delay)
  png(d/'last.png',m.screen())
  m.stop()
  for f in (d/'runtime').glob('*.gd'):png(d/('options' if int(f.stem)<2000 else 'order').__add__('.png'),f.read_bytes())
  z=result[-1];assert z['points'][1]==3 or (z['boss'] and z['points'][0]==1)
  t.save(d/'finish.json',dict(level=8,delay=delay,clear=bool(z['boss'] and z['hp']>z['enemy_hp']),stages=z['stage'],rounds=len(result),wins=sum(a['outcome']=='W' for a in result),elapsed=round(time.monotonic()-start,2),played=m.n,boot=1099))
if __name__=='__main__':main()
