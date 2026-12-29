"""Use the previous player protocol unchanged. Only the postprocessor differs."""
from pathlib import Path
import sys,json,struct
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'iori_daimon_guard_v1'))
from worker import NativeIori, Picture, qneo, out,src
def main():
    directory=Path(sys.argv[1])
    seed=int(sys.argv[2])
    player=NativeIori(directory,seed,qneo,Path('F:/Source/KOF98-Vision-Lab'))
    from policy import Corner
    try:
        with (directory/'bayes.jsonl').open('x',encoding='ascii',buffering=1) as log:
            brain=Corner(seed,lambda event: print(json.dumps(event),file=log))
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
                pad=brain.process(d,i,proposal)
                assert len(brain.note)<=16
                player.pending=pad
                out.write(struct.pack('<HH16s',pad,proposal,brain.note.encode()));out.flush()
    finally:
        player.close()
if __name__=='__main__':main()
