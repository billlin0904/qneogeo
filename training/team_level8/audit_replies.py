"""Offline-only audit of logged overrides, includes two guard controls per attack."""
import sys,csv,json
from collections import Counter
from pathlib import Path
from review_guard import ROOT,inputs,replay,Match,mask,flip
from lab import hp,signed
sys.path.insert(0,str(ROOT.parent/'chizuru/v03'))
from after_guard import AfterGuard,impact,routine,GUARD_STUN
NAMES={27:'八神',2:'大門',15:'神樂'}


def probe_released(m, rows, windows, records):
    """Negative controls: how often would a plain C have worked on a pass?"""
    taken={(e['round'],e['block']) for e in records.values()}
    rejected=[]
    for (n,f),(path,i,enemy) in windows.items():
        if (n,f) in taken:continue
        contact={}
        def attack(direction):
            m.c.load(path)
            if direction:m.r[m.them+0x171]=1
            h,q=m.sample()[:2]
            for t in range(24):
                guard=mask(direction)
                m.step(mask('C') if t<2 else 0,flip(guard) if m.face() else guard)
                r=m.r
                if hp(r,m.me)<h:return '受傷'
                if impact(r,m.them):return '被擋'
                if hp(r,m.them)<q and (not hp(r,m.them) or r[m.them+0xe2]&96==96):
                    if not direction:
                        contact.update(impact=rows[i-1]['round_frame']+t+1,
                                       impact_gap=m.gap(),impact_act=m.sample()[2],damage=q-hp(r,m.them))
                    return '命中'
                if r[0xa83a]==r[0xa83b]==0:break
            return '未中'
        z=rows[i-1]
        cpu,high,low=[attack(d) for d in ('','4','1')]
        rejected.append(dict(game=n,block=f,who=NAMES[z['who']],enemy=enemy,
                    test=z['round_frame']+1,gap=z['gap'],act=z['opp_act'],original=rows[i]['p1'],
                    cpu=cpu,high=high,low=low,all_hit=int(cpu==high==low=='命中'),
                    **{k:contact.get(k) for k in ('impact','impact_gap','impact_act','damage')}))
    return rejected

def test(src):
    meta,games,rows=inputs(src)
    events=[json.loads(line) for line in (src/'after_guard.jsonl').read_text(encoding='utf8').splitlines()]
    records={(e['round'],e['send']):e for e in events if e['event']=='result'}
    cover_log={(e['round'],e['send']):e for e in events if e['event']=='cover'}
    cover_ticks=Counter()
    cover_tests=[]
    snapshots=[]
    windows={}
    loss_state={}
    blocks=[]
    checks=0
    with Match(False) as m:
        for z in replay(m,meta,rows):
            n,f=z['round'],z['round_frame']
            if f>1 and z['hp']<rows[z['frame']-1]['hp']:
                loss_state[z['frame']]=(hex(routine(m.r,m.me)),m.r[m.me+0xe2]&96)
            if f==1:
                a=AfterGuard(z['who'])
                blocks.append(a.events)
            key=a.next(m,f+1)
            if (a.block and (n,a.block['block']) not in windows and f<games[n-1]['frames']
                    and routine(m.r,m.me)==GUARD_STUN and 2<=signed(m.r,m.me+0xd2)<=4
                    and not any(0<m.r[b+0x125]<128 for b in (m.me,m.them))):
                path=m.dir/f'pass-{n}-{f}.state'
                m.c.save(path)
                windows[n,a.block['block']]=(path,z['frame']+1,games[n-1]['enemy'])
            if key is None:continue
            i=z['frame']+1
            assert rows[i]['round_frame']==f+1 and rows[i]['p1']==key,(n,f+1,key,rows[i])
            checks+=1
            if a.hold:
                cover_ticks[n,a.hold['send']]+=1
                if a.hold['send']==f+1:
                    path=m.dir/f'cover-{n}-{f}.state'
                    m.c.save(path)
                    cover_tests.append((n,f+1,path,i))
            if a.active and a.active['send']==f+1:
                path=m.dir/f'reply-{n}-{f}.state'
                m.c.save(path)
                snapshots.append((n,f+1,path,i))
        assert {(n,f) for n,f,_,_ in snapshots}==set(records)
        assert len(snapshots)==len(records)==sum(e['event']=='send' for e in events)
        assert set(cover_ticks)==set(cover_log)
        covers=[]
        for n,f,path,i in cover_tests:
            ev=cover_log[n,f]
            g=games[n-1]
            end=min(g['end'],i+(49 if ev['guard']=='roll' else 23))
            before=rows[i-1]
            loss=before['hp']-rows[end]['hp']
            # Fixed first input for two frames then low guard. The native
            # CPU continues naturally from the same saved game state.
            def other(command):
                m.c.load(path)
                for t in range(i,end+1):
                    k=mask(command if t-i<2 else '1')
                    m.step(k if m.face() else flip(k))
                    if not all(m.sample()[:2]):break
                return before['hp']-hp(m.r,m.me),before['opp_hp']-hp(m.r,m.them)
            jab,paid=other('C')
            low,_=other('1')
            covers.append(dict(game=n,enemy=g['enemy'],block=ev['block'],send=f,guard=ev['guard'],
                               reserve=ev['reserve'],origin=ev['origin'],act=ev['act'],keys=cover_ticks[n,f],
                               ticks=end-i+1,loss=loss,damage=before['opp_hp']-rows[end]['opp_hp'],
                               roll=int(any(z['my_act']==57 for z in rows[i:end+1])),
                               cost=max(0,before['meter']-min(z['meter'] for z in rows[i:end+1])),
                               test_C_loss=jab,test_C_damage=paid,test_low_loss=low))
        details=[]
        for n,f,path,i in snapshots:
            ev=records[n,f]
            g=games[n-1]
            # Read real awarded damage, including the lethal blow on terminal ticks.
            hits=[]
            for t in range(i,min(g['end'],g['first']+ev['f']-2+int(ev['reason']=='terminal'))+1):
                z=rows[t]
                # On a KO tick the game clears the counter before the damage
                # sample. Keep the actual HP paid, not the move's full power.
                if z['opp_hp']<rows[t-1]['opp_hp'] and (z['combo']>0 or z['opp_hp']==0):
                    hits.append((z['round_frame'],z['combo'],rows[t-1]['opp_hp']-z['opp_hp']))
            def guard(direction):
                # Only the private audit copy ever changes P2 ownership.
                m.c.load(path)
                m.r[m.them+0x171]=1
                q0=hp(m.r,m.them)
                for j in range(i,min(g['end']+1,i+24,g['first']+ev['f']-1+int(ev['reason']=='terminal'))):
                    pad=mask(direction)
                    m.step(rows[j]['p1'],flip(pad) if m.face() else pad)
                    if impact(m.r,m.them):return '擋住'
                    if hp(m.r,m.them)==0 or (hp(m.r,m.them)<q0 and m.r[m.them+0xe2]&96==96):return '命中'
                return '未命中'
            stand,low=guard('4'),guard('1')
            # P1 control. Keep the native CPU and compare damage over the
            # same horizon for the actual input and each held guard.
            end=min(i+23,g['end'])
            def defend(direction):
                m.c.load(path)
                h0=hp(m.r,m.me)
                pad=mask(direction)
                for _ in range(i,end+1):
                    m.step(pad if m.face() else flip(pad))
                    if not all(m.sample()[:2]):break
                return h0-hp(m.r,m.me)
            first=hits[0][0] if hits else None
            hurt=next((t for t in range(i,end+1) if t in loss_state),None)
            routine_id,flag=loss_state.get(hurt,('',None))
            after=rows[hurt+1]['my_act'] if hurt and hurt<g['end'] else None
            details.append(dict(game=n,stage=g['stage'],who=NAMES[g['who']],enemy=g['enemy'],
                                block=ev['block'],send=f,time=(i-1)/60,act=ev['enemy_act'],
                                gap=ev['gap'],height=ev['height'],first=first,combo=len(hits),
                                damage=sum(h[2] for h in hits),stand=stand,low=low,reason=ev['reason'],
                                origin=ev['origin'],ticks=end-i+1,actual_loss=rows[i-1]['hp']-rows[end]['hp'],
                                hold_high_loss=defend('4'),hold_low_loss=defend('1'),
                                loss_routine=routine_id,loss_flag=flag,next_act=after,
                                ko=bool(hits and hits[-1][0]==g['frames'] and g['enemy_hp']==0)))
        rejected=probe_released(m,rows,windows,records)
    print('checked',checks,'pads, blocks',list(map(len,blocks)),flush=True)
    print('sent',len(details),'hit',sum(bool(x['first']) for x in details),'both',sum(x['stand']==x['low']=='命中' for x in details))
    lines=['# 三對三防後確反實測','','[完整錄影](Iori-Daimon-Chizuru-Level8.mp4) · [逐局比分](summary.md) · [逐幀按鍵](frames.csv) · [防後事件](after_guard.jsonl)','',
           '時間欄為按 C 時間，連結從格擋前約一秒開始。F 為局內幀。只計共用反擊接管期間的扣血，交回原控制器後的攻防另計。KO 當幀遊戲會清零連擊數，仍按實際扣血計入最後一擊。','',
           '|角色|格擋接觸|嘗試|首擊命中|兩種防守仍中|傷害|','|---|---:|---:|---:|---:|---:|']
    for who,name in NAMES.items():
        group=[d for d in details if d['who']==name]
        cnt=sum(len(b) for g,b in zip(games,blocks) if who==g['who'])
        lines.append(f"|{name}|{cnt}|{len(group)}|{sum(bool(z['first']) for z in group)}|{sum(z['stand']==z['low']=='命中' for z in group)}|{sum(z['damage'] for z in group)}|")
    lines+=['','## 實況介入點','','|時間|局|對戰|擋住 → 按 C|發招距離 / 高度差|命中段數|傷害|預拉站防 / 蹲防|結果|','|---|---:|---|---|---|---:|---:|---|---|']
    for d in details:
        mm,ss=divmod(d['time'],60)
        url="winrate/turning_points.html#%d-%d"%(d['game'],max(1,d['block']-60))
        note='擊倒對手' if d['ko'] else {'miss':'揮空','single_outside_6A':'超出前 A 範圍','single_far_air':'遠距或空中收手','guarded':'被防','new_block':'再擋下一段','interrupted':'被截斷','complete':'完走','daimon_handoff':'近 C 交還大門','unconfirmed':'未確認下一擊','route_release':'交回原策略','no_attack':'未起招','timeout_release':'超過接管時限','not_combo':'連擊中斷','crossed':'換邊','terminal':'終局'}.get(d['reason'],d['reason'])
        lines.append(f"|[{int(mm):02}:{ss:05.2f}]({url})|{d['game']}|{d['who']} vs {d['enemy']}|F{d['block']} → F{d['send']}|{d['gap']} / {d['height']}|{d['combo']}|{d['damage']}|{d['stand']} / {d['low']}|{note}|")
    lines+=['','## 反擊時扣血，改守有沒有用','',
            '從按 C 前同一局面分岔，對手保留原生 CPU。下表只列送鍵起 24 幀內我方扣血的窗口，遇終局提早截斷。收手後扣血也可能落在範圍內，不能將整段損血都歸因於按 C。只掉 1 HP 也不能直接判定為正常格擋，另列原局首次掉血時的狀態與下一幀 ACT。','',
            '|局|角色|按 C|對手動作變化|比較幀數|原局損血|改站防損血|改蹲防損血|原局狀態 / 下一幀 ACT|','|---:|---|---:|---:|---:|---:|---:|---:|---|']
    for d in details:
        if d['actual_loss']:
            lines.append(f"|{d['game']}|{d['who']} vs {d['enemy']}|F{d['send']}|{d['origin']} → {d['act']}|{d['ticks']}|{d['actual_loss']}|{d['hold_high_loss']}|{d['hold_low_loss']}|{d['loss_routine']} / {d['next_act']}|")
    if covers:
        with (src/'multi_guard.csv').open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=list(covers[0]));w.writeheader();w.writerows(covers)
        lines+=['','## 八神多段防守','',
                '每次防守分岔自同一幀另測按 C 兩幀轉蹲防、全程蹲防。原生 CPU 自行出招，觀察 24 幀，防禦取消則看 50 幀，終局提前停止。窗口可能重疊，無法相加當作整場挽回的 HP。[分岔明細](multi_guard.csv)','',
                '|局|對手|對手 ACT|介入|選擇|實戰損血|試按 C 損血|持續蹲防損血|',
                '|---:|---|---|---|---|---:|---:|---:|']
        for z in covers:
            note='續蹲防' if z['guard']=='low' else '前 AB'
            ref=f"winrate/turning_points.html#{z['game']}-{max(1,z['block']-60)}"
            lines.append(f"|{z['game']}|{z['enemy']}|{z['origin']} → {z['act']}|[F{z['send']}]({ref})|{note}|{z['loss']}|{z['test_C_loss']}|{z['test_low_loss']}|")
    if rejected:
        with (src/'guard_pass.csv').open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=list(rejected[0]));w.writeheader();w.writerows(rejected)
        potential=[z for z in rejected if z['all_hit'] and not z['original']&2 and z['impact_act'] in (98,99)]
        lines+=['','## 未接管時的站 C 對照','',
               f"未接管的格擋中，{len(rejected)} 處有可測的防禦硬直尾段。取倒數 2 到 4 幀內首個雙方無停頓點，單按 C 兩幀後放開，觀察 24 幀。對原 CPU、預拉站防、預拉蹲防均命中、原 CPU 分岔命中時動作為 98 或 99 且原本該幀沒按 C 的有 {len(potential)} 處。原控制器可能另有出招，這只是可查的站 C 機會，未比較其他招式收益。[全表](guard_pass.csv)"]
        for z in potential:
            lines.append(f"- 第 {z['game']} 局 {z['who']} 對 {z['enemy']}，F{z['block']} 格擋，F{z['test']} 試按，F{z['impact']} 命中 {z['damage']} HP，距離 {z['gap']} → {z['impact_gap']}。")
    lines+=['','## 核對方式','',f'以原生選單及 1P 輸入冷啟重播，逐幀比對遊戲狀態和 {checks} 個被共用模組接管的按鍵。正式實況不讀檔，不控制 CPU。所有對照只在賽後離線重播進行。','',
            '每次送 C 前各取同一局面，分別改讓對手持續站防或蹲防，沿用原始反擊按鍵最多 24 幀，檢查首擊。即使兩種防守都來不及，也未窮舉所有取消、受身與無敵技。']
    (src/'after_guard.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    if details:
        with (src/'after_guard.csv').open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=list(details[0]));w.writeheader();w.writerows(details)

if __name__=='__main__':test(Path(sys.argv[1]))
