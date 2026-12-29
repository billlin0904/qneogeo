"""New P2 worker on the existing wire protocol, including the final applied pad."""
from pathlib import Path
import json,sys,struct
HERE=Path(__file__).resolve().parent
V2=HERE.parent/'iori_daimon_corner_v2'
sys.path.insert(0,str(HERE.parent/'iori_daimon_guard_v1'))
from worker import NativeIori, Picture, qneo, out, src

def main(path,seed):
    player=NativeIori(path,seed,qneo,Path('F:/Source/KOF98-Vision-Lab'))
    sys.path[:0]=[str(V2),str(HERE.parent/'iori_daimon_corner_v3')]
    from exit_guard import ExitGuard
    try:
        with (path/'bayes.jsonl').open('x',encoding='ascii',buffering=1) as f:
            brain=ExitGuard(seed,lambda row:print(json.dumps(row),file=f))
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
                proposal=player.choose(ram,frame)
                d,i=player.fighters(ram)
                pad=brain.process(d,i,proposal,ram[0x84e2],ram[0x82b1])
                assert len(brain.note)<=16
                player.pending=pad
                out.write(struct.pack('<HH16s',pad,proposal,brain.note.encode()));out.flush()
    finally:
        player.close()

if __name__=='__main__':main(Path(sys.argv[1]),int(sys.argv[2]))
