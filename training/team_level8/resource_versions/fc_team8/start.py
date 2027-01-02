from pathlib import Path
import time, os, re, subprocess as sp, sys, ast
home=Path(__file__).resolve().parent
bin=home/'bin'
teamdir=Path('F:/Source/qneogeo/training/team_level8')
def run(folder,lua,bios):
    folder.mkdir()
    raw=(home/'kof98.orig').read_bytes()
    path=bin/'config/games/kof98.ini'
    path.write_bytes(re.sub(rb'("System" +constant )0x80',rb'\g<1>0x%02x'%bios,raw))
    script=folder/'start.lua'
    script.write_text('local dest="'+folder.as_posix()+'/"\n'+(home/'inputs.lua').read_text()+lua,encoding='ascii')
    si=sp.STARTUPINFO()
    si.dwFlags|=sp.STARTF_USESHOWWINDOW
    si.wShowWindow=0
    return sp.Popen([str(bin/'fcadefbneo.exe'),'kof98',script.as_posix()],cwd=bin,startupinfo=si,creationflags=sp.CREATE_NO_WINDOW)
def menu():
    keys=ast.literal_eval(re.search("(?m)^KEYS=(.*)",(teamdir/'team.py').read_text(encoding='utf8'))[1])
    v=[0]*2+[8]*10+[0]*91
    for i,ch in enumerate(keys):
        v+=[0]*70 if ch=='_' else [dict(u=16,d=32,r=128,l=64,a=1,b=256)[ch]]*4+[0]*12
    return v
def finish(p):
    if p.poll() is None:p.terminate()
    p.wait(timeout=8)
if __name__=='__main__':
    bios=int(sys.argv[1],16)
    d=home/sys.argv[2]; delay=int(sys.argv[3]) if len(sys.argv)>3 else 1099
    lua='local delay='+str(delay)+'\nlocal pads={'+','.join(map(str,menu()))+'}\n'+(home/'probe.lua').read_text()
    p=run(d,lua,bios)
    try:
        for _ in range(130):
            time.sleep(.2)
            if (d/'done').exists() or p.poll()!=None:break
        print(p.poll(),(d/'log').read_text()[-750:] if (d/'log').exists() else 'No script')
    finally:finish(p)
