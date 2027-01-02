from base import *
import shutil,subprocess as sp,time
D=OUT/'resume'
def duplicate(folder,audio=False):
 folder.mkdir()
 for k in ['config/games','savestates','ROMs','support','screenshots','recordings','ui']:(folder/k).mkdir(parents=True,exist_ok=True)
 for f in (FC/'bin').iterdir():
  if f.suffix in ('.dll','.exe'):shutil.copyfile(f,folder/f.name)
 shutil.copyfile(FC/'lane3/bin/config/games/kof98.ini',folder/'config/games/kof98.ini')
 shutil.copyfile(FC/('sound' if audio else 'bin')/'config/fcadefbneo.ini',folder/'config/fcadefbneo.ini')
def launch(d,lua):
 f=d/'check.lua';f.write_text(lua,encoding='ascii')
 si=sp.STARTUPINFO();si.dwFlags|=sp.STARTF_USESHOWWINDOW;si.wShowWindow=0
 proc=sp.Popen([str(d/'fcadefbneo.exe'),'kof98',f.as_posix()],cwd=d,startupinfo=si,creationflags=sp.CREATE_NO_WINDOW)
 try:
  for _ in range(800):
   time.sleep(.45)
   if (d/'verify.log').exists():
    last=(d/'verify.log').read_text().strip().splitlines()[-1]
    if not last.startswith('ok '):
     print(last,flush=True);assert last.startswith('complete');return
   if proc.poll()!=None:break
  raise RuntimeError('checkpoint replay failed')
 finally:
  if proc.poll()==None:proc.terminate()
  proc.wait()
if __name__=='__main__':
 duplicate(D)
 lua=(FC/'lane3/attempt/verification/start.lua').read_text().replace((FC/'lane3/attempt/verification').as_posix(),D.as_posix())
 lua=lua.replace('if count%5000==0',"""if count%120==0 or count==23809 or count==23810 then savestate.save(dest..count..'.fs') end
  if count%1000==0""")
 launch(D,lua)
