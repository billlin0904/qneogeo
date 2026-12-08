"""Run all recorded ACT 158 -> anti-throw UP starts under fixed human input."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from verify import actors, check, VICE, HERE, read, FbneoClient
from jump_counter import JumpCounter

SERIES = HERE/"series"/"20261208-212215-235590"


def run():
    conf = json.loads(Path("F:/Source/qneogeo-ppo-review/runs/cpu8_kyo/setup/manifest.json").read_bytes())
    results = []
    with TemporaryDirectory() as tmp, FbneoClient(*(conf[k]["path"] for k in ("runtime","core","rom")),
                                                 conf["system_dir"],tmp) as c:
        save = Path(tmp)/"branch.state"
        for file in sorted(SERIES.glob("round-??.csv")):
            rows = read(file)
            c.load(VICE/"opening.state")
            now = actors(c)
            for idx,row in enumerate(rows):
                old = now
                c.step(int(row["vice_pad"]),int(row["iori_pad"]))
                now = actors(c)
                check(now,row)
                if not (old[0].animation != 158 and now[0].animation == 158 and
                        idx+1<len(rows) and int(rows[idx+1]["iori_pad"])==16):
                    continue
                c.save(save)
                for h in (0,190,200,205,211,216):
                    c.load(save)
                    before,pair=old,now
                    mod=JumpCounter(h)
                    hurts=[]
                    captured=[]
                    for dt,r in enumerate(rows[idx+1:idx+155],1):
                        pad=int(r["iori_pad"])
                        if h:
                            pad=mod.apply(dt,before,pair,pad,dt==1,c.ram())
                        c.step(int(r["vice_pad"]),pad)
                        before,pair=pair,actors(c)
                        v,i=pair
                        if before[1].animation<400<=i.animation:
                            captured.append(dt)
                        if before[0].hp>v.hp:
                            hurts.append((dt,i.animation,before[0].hp-v.hp,c.ram()[0x82B1]))
                        if not h:
                            check(pair,r)
                        if min(v.hp,i.hp)==0:
                            break
                    results.append(dict(round=file.stem,frame=idx+1,height=h,dist=row["distance"],
                                        press=mod.press,hit=mod.impact,close=mod.close,ground_hits=len(mod.route.hits),
                                        grabs80=[g for g in captured if g<=80],hits=hurts))
                c.load(save)
    with (HERE/"jump_counter_branches.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__=="__main__":
    run()
