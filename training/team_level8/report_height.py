"""Summarise the separate paired posture, handoff, replay and policy checks."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from height_guard import TEAM, TABLE, load_table

HERE=Path(__file__).resolve().parent
NAMES={27:'八神庵',2:'大門五郎',15:'神樂千鶴'}


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return [{k:int(v) if v.isdigit() else v for k,v in row.items()} for row in csv.DictReader(f)]


def save(path,rows):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def high_case(z):
    return z['low_loss']>0 and z['high_blocks']>0 and z['high_loss']==0


def low_case(z):
    return z['high_loss']>0 and z['low_blocks']>0 and z['low_loss']==0


def protected(z):
    return z['auto_blocks']>0 and z['auto_loss']==0


def report(out):
    data=[z for who in TEAM for z in read(out/f'paired{who}/fixtures.csv')]
    forms=sorted({k[:2] for k in load_table()})
    assert len(forms)==51
    assert len({(z['who'],z['ch'],z['ex'],z['side'],z['move']) for z in data})==len(data)
    names={int(row['角色ID']):row['角色'] for row in csv.DictReader((TABLE.parents[1]/'roster.csv').open(encoding='utf-8-sig'))}
    groups=[]
    for who in TEAM:
        for ch,ex in forms:
            for side in (0,1):
                subset=[z for z in data if (z['who'],z['ch'],z['ex'],z['side'])==(who,ch,ex,side)]
                assert subset
                mid=[z for z in subset if high_case(z)]
                low=[z for z in subset if low_case(z)]
                groups.append(dict(who=NAMES[who],opponent=names[ch],ch=ch,ex=ex,side=side,
                              trials=len(subset),overhead=len(mid),blocked=sum(map(protected,mid)),
                              low=len(low),low_blocked=sum(map(protected,low)),
                              worse=sum(z['auto_loss']>z['low_loss'] for z in subset)))
    forks=read(out/'same/forks.csv')
    audit=json.loads((out/'same/audit.json').read_text())
    full=read(out/'full/closed.csv')
    hand=read(out/'drivers/handoff.csv')
    assert len(full)==audit['fights']==24 and len(hand)==15
    assert len({r['round'] for r in full})==24
    table=json.loads(TABLE.read_bytes())
    high=[z for z in data if high_case(z)]
    low=[z for z in data if low_case(z)]
    worse=[z for z in data if z['auto_loss']>z['low_loss']]
    wins=lambda rows:sum(z['hp']>z['q'] for z in rows)
    old=lambda rows:sum(z['old_hp']>z['old_q'] for z in rows)
    out_lines=[]
    put=out_lines.append
    put('# KOF ’98 三對三｜跨角色中段防禦實測')
    put(f"\n原錄影 `{Path(audit['src']).name}` 共 {audit['frames']:,} 幀，核對 {audit['active']:,} 個交戰幀的血量、動作碼、距離、連段數及氣珠。從原本各局的開場和繼承血量分別重打，隊員合計從 {old(full)}/{len(full)} 勝變為 {wins(full)}/{len(full)} 勝。這些局面取自同一路線，不能直接推算新開局的通關率。")
    put('\n## 一、原局的六次失守')
    put('\n|對手|原局掉血幀|ACT|首次改鍵|新版格擋幀|損血變化|')
    put('|---|---:|---:|---:|---|---:|')
    targets={(2,357),(2,492),(2,691),(2,1902),(20,3434),(20,3781)}
    focus=[z for z in forks if (z['round'],z['old_damage_frames']) in targets]
    assert len(focus)==6
    for z in focus:
        guards='、'.join('F'+s for s in str(z['auto_guard_frames']).split())
        put(f"|{names[z['foe']]}|R{z['round']} F{z['old_damage_frames']}|{z['act']}|F{z['start']}|{guards}|{z['old_loss']} → {z['auto_loss']}|")
    put(f"\n六個獨立分岔有 {sum(z['auto_blocks']>0 and not z['auto_loss'] for z in focus)}/6 格擋且未損血。六次原局損血合計 {sum(z['old_loss'] for z in focus)} HP。原片 R20 F3781 已 KO，之後的格擋採末幀蹲後輸入延長測試，CSV 的 auto_extension 標出額外幀數。")
    put(f"\n在原按鍵流逐幀比對，每個對手 ACT 從首次改鍵分岔，直到該 ACT 結束或最多 70 幀。共 {len(forks)} 段有變化，獨立窗口內損血合計 {sum(z['old_loss'] for z in forks)} → {sum(z['auto_loss'] for z in forks)} HP。各點都從原局各自還原，不能把這個數字當成單局多保住的 HP。")
    put('\n## 二、同開場重新決策至終局')
    put('\n|隊員|原勝場|新版勝場|局數|中段站防介入幀|')
    put('|---|---:|---:|---:|---:|')
    for who in TEAM:
        sample=[z for z in full if z['who']==who]
        put(f"|{NAMES[who]}|{old(sample)}|{wins(sample)}|{len(sample)}|{sum(z['edits'] for z in sample)}|")
    put('\n下表只列實際按鍵有所變動的回合，血量以我方／對手表示。')
    put('\n|回合|隊員|對手|首次分歧|原終局 HP|新終局 HP|')
    put('|---:|---|---|---:|---:|---:|')
    for z in full:
        if z['first_diff']:
            put(f"|{z['round']}|{NAMES[z['who']]}|{names[z['enemy']]}|F{z['first_diff']}|{z['old_hp']}／{z['old_q']}|{z['hp']}／{z['q']}|")
    put('\n## 三、全角色形態的站蹲防對照')
    put(f"\nFBNeo 腳本測試共 {len(data):,} 組。三人各對 38 個原角色與 13 個變體，雙側各測。每組從相同存檔測蹲防、出招後站防及自動修正。只有蹲防掉血且站防確實擋住並零損血，才算有效中段樣本。下段反向認定。揮空、可雙防、只有受傷而無對照者不算成功。")
    put('\n|隊員|有效對手形態 × 側別|跳攻擊格擋|地面中段格擋|下段格擋|')
    put('|---|---:|---:|---:|---:|')
    for who in TEAM:
        cases=[z for z in high if z['who']==who]
        air=[z for z in cases if z['move'] not in ('6A','6B')]
        ground=[z for z in cases if z['move'] in ('6A','6B')]
        lows=[z for z in low if z['who']==who]
        score=lambda s:f'{sum(map(protected,s))}/{len(s)}'
        put(f"|{NAMES[who]}|{sum(g['who']==NAMES[who] and g['overhead']>0 for g in groups)}/102|{score(air)}|{score(ground)}|{score(lows)}|")
    put(f"\n全體中段 {sum(map(protected,high))}/{len(high)}，下段 {sum(map(protected,low))}/{len(low)}。全部試次中，相較原蹲防損血增加的有 {len(worse)} 組。固定招式和距離的防禦層測試無法代表所有角色的全招式防守率。")
    put('\n## 四、接入與限制')
    put(f"\n- 三對三入口採用大門 v1.8 實測表。{len(table):,} 個有效索引中，{len(load_table())} 個需站防。索引含對手角色、變體、ACT 與打擊段數。只用當下狀態和過去的格擋資訊。")
    put('- 羅伯特跳攻擊原本沿用蹲後。金卡法 ACT 224 首腳格擋後，推離距離一度由 86 增至 114。第二腳依同一招的後續時間窗續守，換招立即重新判斷。京與夏爾米首段揮空時，後段會提早，另按未發生停頓的時間判定。')
    put('- 跳入雙方水平距離不超過 7 且高度差大於 6 時保留原換邊處理。既有 AB、拆投、連段和防後確反的指令優先。神樂在新選招前先檢查中段，防止已看到跳 D 仍搶站 C。')
    put(f"- 另以實際三個控制器接手共 {len(hand)} 組。{sum(z['blocks']>0 for z in hand)} 組出現格擋，{sum(z['loss']>0 for z in hand)} 組掉血。大門對金卡法、坂崎良有前 AB 指令，這兩組不列作格擋。")
    put('- 僅修改 Team Play 實戰接線，未改個人單打入口、模型權重或收益矩陣。原對戰、開場存檔及新試驗各自保存。')
    put('\n## 原始紀錄')
    put('\n[各角色與側別](coverage.csv) · [全部站蹲對照](paired.csv) · [原局分岔](same/forks.csv) · [重新決策](full/closed.csv) · [逐幀紀錄](full/steps.csv) · [實戰接手](drivers/handoff.csv)')
    save(out/'coverage.csv',groups)
    save(out/'paired.csv',data)
    (out/'summary.md').write_text('\n'.join(out_lines)+'\n',encoding='utf8')
    files=[TABLE]+[HERE/n for n in ('team.py','controller.py','height_guard.py','broadcast.py','test_height_guard.py','check_height.py','report_height.py')]
    (out/'hashes.json').write_text(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},indent=2),encoding='utf8')
    print(len(data),len(high),sum(map(protected,high)),len(low),sum(map(protected,low)),len(worse),old(full),wins(full))


if __name__=='__main__':
    report(Path(sys.argv[1]))
