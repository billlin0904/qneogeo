"""Read the existing Joe experiment and export frame-aligned evidence for each branch."""
import argparse
import csv
import json
from pathlib import Path
import cv2
import numpy as np
import torch

from check_cover import Match, GuardDriver, SEED, MODEL, load, attach_cover, enable, advance
from cover import zone, contact
from fight_review import estimate
from panel import gamepic


def csv_rows(file):
    with file.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            yield {k:int(v) if v.lstrip("-").isdigit() else v for k,v in row.items()}


def frame_info(m, key):
    hp, other, act, cpu, dist = m.sample()[:5]
    return [hp, other, act, cpu, dist, key, round(estimate(hp, other)*100, 2)]


def collect(src, experiment, out):
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    net,book=load(MODEL)
    enable(book)
    attach_cover(book)
    pairs=list(csv_rows(experiment/"paired.csv"))
    by_start={}
    retain=set()
    for a in pairs:
        pivot=a["global_frame"]-int(a["kind"]=="far")
        assert pivot not in by_start
        by_start[pivot]=a
        retain.update(range(pivot,pivot+91))
    rows=[None]+list(csv_rows(src/"frames.csv"))
    assert len(pairs)==16 and len(rows)==35916
    originals={}
    cues=[]
    out.mkdir(exist_ok=False,parents=True)
    with Match(True) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(json.loads((src/"manifest.json").read_bytes())["intro"]):
            m.step(0)
        last_hit={}
        for z in rows[1:]:
            f,n=z["frame"],z["round"]
            m.step(z["p1"])
            if z["round_frame"]>1 and z["hp"]<rows[f-1]["hp"]:
                last_hit[n]=z["round_frame"]
            if f in by_start:
                a=by_start[f]
                assert n==a["game"] and z["round_frame"]==a["local_frame"]-int(a["kind"]=="far")
                assert a["kind"]=="far" or contact(m)
                a["last_hit"]=last_hit.get(n,-1000)
                m.c.save(m.dir/f"{f}.state")
            if f in retain:
                assert m.sample()[:7]==tuple(z[k] for k in ("hp","opp_hp","my_act","opp_act","gap","combo","meter"))
                originals[f]=gamepic(m.c).copy(),frame_info(m,z["p1"])
        for f,a in by_start.items():
            m.c.load(m.dir/f"{f}.state")
            book.cover_counts.clear()
            d=GuardDriver(m,book)
            d.last_hit=a.pop("last_hit")
            d.frames=rows[f]["round_frame"]
            if a["kind"]=="block":
                d.trigger=dict(f=d.frames,act=rows[f]["my_act"],gap=m.gap())
                d.arm(zone(m.gap()))
                d.previous_block=True
            gen=np.random.default_rng(SEED+a["global_frame"])
            assert frame_info(m,0)[:5]==originals[f][1][:5]
            before=[originals[f+i][1] for i in range(91)]
            after=[before[0]]
            display=[]
            for i in range(91):
                left=originals[f+i][0]
                if i==0:
                    right=left
                else:
                    key,done=advance(d,net,gen,[],a["game"])
                    if i==1:
                        assert d.name==a["new_first"]
                    assert not done or i==90
                    after.append(frame_info(m,key))
                    right=gamepic(m.c)
                display.append(np.hstack((left,right)))
            for series,k in ((before,"old"),(after,"new")):
                for j,measure in enumerate(("loss","damage")):
                    assert series[0][j]-series[-1][j]==a[f"{k}_{measure}"]
            # One sprite sheet per decision. Both views share one integer frame index.
            height,width,_=display[0].shape
            sheet=np.vstack([np.hstack(display[i:i+7]) for i in range(0,91,7)])
            file=out/f"pair-{f}.png"
            assert cv2.imwrite(str(file),sheet,[cv2.IMWRITE_PNG_COMPRESSION,1])
            cues.append(dict(**a,origin=f,picture=file.name,width=width,height=height,old=before,new=after))
            print(f,a["old_loss"],a["new_loss"],'OK',flush=True)
    (out/"evidence.json").write_text(json.dumps(cues,separators=(",",":")),encoding="utf8")


def render(out):
    layout=Path(__file__).with_name("compare_joe.html").read_text(encoding="utf8")
    data=(out/"evidence.json").read_text(encoding="utf8")
    (out/"compare.html").write_text(layout.replace("/*EVIDENCE*/",data),encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("src",type=Path)
    cli.add_argument("experiment",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--layout-only",action="store_true")
    args=cli.parse_args()
    if not args.layout_only:
        collect(args.src,args.experiment,args.out)
    render(args.out)
