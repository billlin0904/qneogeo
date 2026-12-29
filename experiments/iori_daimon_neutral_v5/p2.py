"""Iori v4 plus a narrow change to the original visual throw detector and range game."""
from pathlib import Path
import sys,json,struct
from space_game import Space,clock,far_tech,ready
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'iori_daimon_guard_v1'))
from worker import NativeIori,Picture,qneo,out,src

def main(path,seed,at):
    player=NativeIori(path,seed,qneo,Path('F:/Source/KOF98-Vision-Lab'))
    sys.path[:0]=[str(ROOT.parent/f'iori_daimon_corner_v{j}') for j in (4,3,2)]
    from exit_guard import ExitGuard
    from eval_iori_guard import Controller
    old=Controller.act
    try:
        with (path/'bayes.jsonl').open('x',encoding='ascii',buffering=1) as log, (path/'iori.jsonl').open('x',encoding='ascii',buffering=1) as events:
            def write(z):print(json.dumps(z),file=events)
            game=Space('i',seed,write)
            brain=ExitGuard(seed,lambda z:print(json.dumps(z),file=log))
            def filtered(ctrl,choice,state):
                nonlocal filtered_now
                # Only the original throw-escape class. Never strip a real combo C.
                i,d=state
                if frame>=at and not ctrl.lock and far_tech(choice,i,d):
                    filtered_now=True
                    choice=int(ctrl.logits[:2].argmax())
                return old(ctrl,choice,state)
            Controller.act=filtered
            out.write(b'READY');out.flush()
            pad=0
            for frame in range(1,8502):
                hdr=src.read(6)
                if not hdr:break
                w,h,p=struct.unpack('<HHH',hdr)
                ram=src.read(65536)
                pic=Picture(src.read(h*p),w,h,p) if w else None
                if frame>1:player.after(ram,frame-1,pad,pic)
                if player.done:
                    out.write(b'END!');out.flush();break
                filtered_now=False
                proposal=player.choose(ram,frame)
                d,i=player.fighters(ram)
                game.watch(d,i)
                pad=brain.process(d,i,proposal,ram[0x84e2],ram[0x82b1])
                note=brain.note
                if filtered_now:
                    write(dict(frame=frame,event='filter',gap=abs(d.x-i.x),act=i.animation,pad=proposal))
                locked=note or brain.play or brain.escape or brain.lock or brain.hop is not None or brain.probe or brain.wait
                if locked:game.move=None
                if not locked and frame>=at:
                    key=game.use(d,i,clock(ram[0xa83b]),pad in (0,32,64,96,128,160))
                    if key is not None:pad,note=key,game.tag
                    elif filtered_now:note='tech_range'
                assert len(note)<=16
                player.pending=pad
                out.write(struct.pack('<HH16s',pad,proposal,note.encode()));out.flush()
    finally:
        Controller.act=old
        player.close()
if __name__=='__main__':main(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
