import sys,csv,json,struct,time,hashlib,shutil
from collections import Counter
from start import home,bin,teamdir,run,finish,menu
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prepare(d):
 summary=read(d/'finish.json')
 g=read(d/'results.json')
 frames=list(csv.DictReader((d/'frames.csv').open(encoding='utf8')))
 pads=[u[0] for u in struct.iter_unpack('<H',(d/'p1.u16').read_bytes())]
 assert len(frames)==len(pads)==summary['played']
 intro=[0]*summary['delay']+menu()
 assert pads[:len(intro)]==intro and not any(v&12 for v in pads[len(intro):])
 active=0
 for idx,z in enumerate(g):
  assert z['who']==[27,2,15][z['points'][1]-(z['outcome']!='W')]
  assert (z['hp'],z['enemy_hp'])==tuple(int(frames[z['end']-1][k]) for k in ('hp','opp_hp'))
  assert (d/f'r{idx+1:02}_start.png').exists() and (d/f'r{idx+1:02}_end.png').exists()
 assert (d/'runtime/emu.log').read_text().strip().endswith('finished '+str(len(frames)+1099))
 with (d/'verify.dat').open('x',encoding='ascii',newline='') as f:
  for i,(z,k) in enumerate(zip(frames,pads)):
   assert int(z['frame'])==i+1 and int(z['p1'])==k and int(z['p2'])==0
   a=[str(k),z['clock_bcd']]
   if int(z['round_frame']):
    active+=1
    a.extend(z[n] for n in ('who','cpu','hp','opp_hp','my_act','opp_act','gap','meter'))
    a.append('129')
   f.write(' '.join(a)+'\n')
 assert active==sum(z['frames'] for z in g)
 return len(frames),active
def verify(d):
 total,active=prepare(d)
 script='local source=[['+d.as_posix()+'/]]\nlocal fast=true\n'+(home/'verify.lua').read_text()
 target=d/'verification'
 p=run(target,script,0x8f)
 try:
  status=target/'verify.log'
  last=''
  for _ in range(1800):
   if status.exists():
    msg=status.read_text().strip().splitlines()
    if msg and msg[-1]!=last:
     last=msg[-1]
     print(last,flush=True)
     if not last.startswith('ok '):break
   time.sleep(.25)
  assert last==f'complete {total} {active}',last
 finally:finish(p)
 result=dict(emulator=sha(bin/'fcadefbneo.exe'),same_exe=sha(bin/'fcadefbneo.exe')==sha(Path('G:/Fightcade/emulator/fbneo/fcadefbneo.exe')),frames=total,combat_frames=active,clock=True,characters_hp_acts_gap_meter_cpu=True,
 hashes={a:sha(d/a) for a in ['verify.dat','frames.csv','p1.u16','results.json','finish.json','manifest.json','options.png','order.png']})
 (d/'verified.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':verify(home/sys.argv[1])
