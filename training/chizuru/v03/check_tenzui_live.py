"""Read-only comparison from recorded inputs. Neither side's RAM is edited."""
import copy
import csv
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from single_live import pick, MODEL, panel
from strategy import Driver, Match, load
from punish import PunishDriver
from tenzui import attach, TenzuiDriver
from check_punish import write


def fork(m, net, old, rng, start, cls, mirror, dest):
    d = cls(m,old.book)
    for attr in ('memory','history','events','current','ctx','last_game','name','frames','last_choice','wake'):
        setattr(d,attr,copy.deepcopy(getattr(old,attr)))
    rng = copy.deepcopy(rng)
    first = None
    result = {}
    hits = []
    hp,life = m.sample()[:2]
    prev = life
    for f in range(start, start+200):
        d.events.clear()
        pad = d.poll()
        if pad is None:
            pad,top,c = pick(d,net,rng)
            if first is None:
                first = f
                if mirror:
                    assert f==start+25 and c['source']=='punish_169'
                else:
                    assert f==start and c['action']=='poke'
            else:
                result = dict(next_frame=f,action=c['action'],source=c['game'].get('table',''),
                              w=c['game'].get('clock',0),top=json.dumps(top))
                break
        assert not d.tick(pad)
        h,p,x,y,g,q,b,*_ = m.sample()
        if p < prev:
            hits.append([f,x,q,prev-p])
            prev = p
        if cls is TenzuiDriver and hits and q==4 and f==hits[-1][0]+5:
            label = '下 C' if hits[0][1]==106 else '近站 C'
            img = panel.render(m.c,0,m.r[m.them+112],(0,0),h,p,b,'poke',(),q,4,0,
                               '重播分岔  /  不計入原戰績',0,0)
            img[:48,:960] = panel.patch(960,48,'原片分岔    /    神樂千鶴    vs.    '+panel.enemy(m.r[m.them+112])+f'      •      F{start} 起')
            for y0,height,msg in [(6,46,'CHIZURU   /   v0.3+T'),(272,42,'四連擊  /  命中確認'),
                                  (314,44,label+' → 前 A → 祝詞 → 天瑞'),
                                  (362,48,'原生 CPU    /    同局面重測'),(412,48,f'本段傷害   {life-p} HP'),
                                  (463,48,f'分岔幀號   F{f}'),(597,50,'未修改雙方血量與氣量')]:
                img[y0:y0+height,975:1275] = panel.patch(300,height,msg)
            assert cv2.imwrite(str(dest/f'F{start}-four.png'),img)
    assert first and result
    assert [r[2] for r in hits]==([1,2,3,4] if cls is TenzuiDriver else [1,2,3])
    if cls is TenzuiDriver:
        assert result['source'].startswith('ten-') and result['action'].startswith('wake_')
    # Execute only that first subsequent decision, to the next decision
    # boundary. Keep it out of the combo count and the four-hit damage.
    extra, remaining, n0 = [], p, d.updates
    for t in range(360):
        done = d.tick(pad)
        own,target,act,enemy,dist,rush,stock,*_ = m.sample()
        if target < remaining:
            extra.append([f+t,act,rush,remaining-target])
        if cls is TenzuiDriver and rush==3 and len(extra)==3 and f+t==extra[-1][0]+5:
            img = panel.render(m.c,0,m.r[m.them+112],(0,0),own,target,stock,c['action'],top,
                               rush,4,int(act==178),'重播分岔  /  不計入原戰績',0,0)
            img[:48,:960] = panel.patch(960,48,'原片分岔    /    神樂千鶴    vs.    '+panel.enemy(m.r[m.them+112])+f'      •      F{start} 起')
            for y0,height,msg in [(6,46,'CHIZURU   /   v0.3+T'),(272,42,'天瑞倒地  /  第二次進攻'),
                                  (314,44,'下 B → 下 A → 零技之礎'),
                                  (597,50,f'四連 {life-p}  ＋  三連 {p-target} HP')]:
                img[y0:y0+height,975:1275] = panel.patch(300,height,msg)
            assert cv2.imwrite(str(dest/f'F{start}-wake.png'),img)
        remaining = target
        if done:
            break
        pad = d.poll()
        if pad is None:
            break
    else:
        raise AssertionError('no next decision before timeout')
    result.update(next_hits=json.dumps(extra),next_damage=p-target,next_taken=h-own,
                  next_updates=d.updates-n0,next_frames=t+1,next_stock=stock)
    return dict(start=start,driver=cls.__name__,first=first,hits=json.dumps(hits),
                damage=life-p,stock=b,opp_hp=p,hp=h,**result)


def replay(m, net, book, src, targets, mirror, dest):
    meta = json.loads((src/'manifest.json').read_bytes())
    rng = np.random.default_rng(meta['seed'])
    m.me,m.them,m.side = 0x8100,0x8300,0
    for _ in range(meta['intro']):
        m.step(0)
    snap = m.dir/'live.state'
    with (src/'frames.csv').open() as stream:
        for i,r in enumerate(csv.DictReader(stream),1):
            assert i==int(r['frame']) and int(r['p2'])==0
            if not int(r['round_frame']):
                m.step(int(r['p1']))
                continue
            if int(r['round_frame'])==1:
                old = Driver(m,book)
            if i in targets:
                m.c.save(snap)
                for cls in (PunishDriver,TenzuiDriver):
                    row = fork(m,net,old,rng,i,cls,mirror,dest)
                    print(i,row['driver'],row['damage'],row['action'],row['w'],flush=True)
                    yield row
                    m.c.load(snap)
            old.events.clear()
            pad = old.poll()
            if pad is None:
                pad,_,_ = pick(old,net,rng)
            assert pad==int(r['p1']),i
            old.tick(pad)
            assert tuple(m.sample()[:7])==tuple(int(r[k]) for k in
                    'hp opp_hp my_act opp_act gap combo meter'.split()),i
            if i>=max(targets):
                break


if __name__=='__main__':
    torch.set_num_threads(1)
    out, mirror, kim = map(Path,sys.argv[1:4])
    if len(sys.argv)==5:
        # One lifetime per native video core.
        mode = sys.argv[4]
        net,book = load(MODEL)
        attach(book)
        src,targets,vs = (mirror,[2410,2515,3420],True) if mode=='mirror' else (kim,[18370],False)
        with Match(True) as m:
            write(out/(mode+'.csv'),list(replay(m,net,book,src,targets,vs,out)))
        sys.exit(0)
    out.mkdir(exist_ok=False)
    rows = []
    for mode in ('mirror','kim'):
        subprocess.run([sys.executable,'-X','utf8','-B',*sys.argv,mode],check=True)
        with (out/(mode+'.csv')).open() as f:
            rows.extend(csv.DictReader(f))
    assert len(rows)==8
    write(out/'live.csv',rows)
