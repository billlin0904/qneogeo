"""Generate the Traditional Chinese comparison from audited tables."""
from humanstats21 import B,R,read,count,nsum
import json
from collections import Counter

versions=('v19','v20','v21')
def label(v):return v[:2]+'.'+v[2:]
def main():
    s=json.loads((R/'overall.json').read_text())
    metrics,changes,ev,x=(s[k] for k in ('metrics','difference','evidence','extra'))
    ranks=read(R/'ranking.csv')
    ht=json.loads((R/'human_stats.json').read_text())
    h0=json.loads((B.parent/'v20/results/human_stats.json').read_text())
    a=ht['late'];w=ht['wall'];j=ht['jab'];t=ht['throw'];z=ht['continuous']
    b=changes['v19'];c=changes['v20'];m=metrics['v21'];e=ev[-1]
    impact={r['group']:r for r in read(R/'first_impact.csv')}
    attribution=read(R/'arbitration.csv')
    cases=read(R/'human_comparison.csv')
    priority=Counter(row['owner'] for row in attribution if row['kind']=='priority')
    whiffs=[r for r in cases if r['kind']=='throw' and r['v20']=='none' and r['v21']=='miss']
    assert len(whiffs)==6 and len(cases)==242
    assert all(a[k]==h0['late'][k] for k in ('new_loss6','act51','punish','punish_damage'))
    assert not x['under87']
    out=[]
    def add(*lines):out.extend(lines)
    def delta(d):return f"{d['n']:+,} 勝（{d['pp']:+.2f} 個百分點）"
    def interval(d):return f"[{d['lo']:+.2f}, {d['hi']:+.2f}]"
    def verdict(d):return '整群區間支持勝率提升' if d['lo']>0 else '整群區間支持勝率下滑' if d['hi']<0 else '區間含 0，尚不能確定勝率有差異'
    add('# 大門 v2.1｜距離 87 煞車與專屬防守','',
        f"**Level 8 共 {m['w']:,} 勝、{m['l']:,} 敗、{m['draw']} 和，勝率 {m['wr']:.2f}%。** 對 v2.0 為 {delta(c)}，{verdict(c)}。對 v1.9 為 {delta(b)}，{verdict(b)}。",'',
        f"你開始用前 B 壓制的第 23–40 局，v2.1 維持 v2.0 的防守效果，77 次中有 {a['new_loss6_n']} 次挨打。79 個原投技分岔則多了 6 次揮空，抓到的總次數持平。",'',
        '![大門三版戰績與抓投比較](results/comparison.png)','',
        '## 1　全角色同開局對戰','',
        '|版本|勝|敗|和|勝率|大門 P1 勝／2550|大門 P2 勝／2550|時間到|總幀數|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for v in versions:
        r=metrics[v]
        add(f"|{label(v)}|{r['w']:,}|{r['l']:,}|{r['draw']}|{r['wr']:.2f}%|{r['p1']:,}|{r['p2']:,}|{r['clock_end']}|{r['frames']:,}|")
    add('','每列均為 AES Level 8 單局，51 種角色形態各 100 局，左右各 50。每組延遲 150–199 對應種子 170000–170049。v2.1 重新實跑，v1.9 與 v2.0 讀回先前結果。逐局比對開局 RAM SHA-256、角色、座位、種子及逐幀檔雜湊。和局按未勝計，遊戲時間到照血量結算。','',
        '|v2.1 對照|未勝變勝|勝變未勝|淨勝差|勝率差（百分點）|95% 整群區間|配對 p|按鍵有別的局數|形態升／平／降|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for v in ('v19','v20'):
        r=changes[v]
        add(f"|{label(v)}|{r['gain']}|{r['lost']}|{r['n']:+}|{r['pp']:+.2f}|{interval(r)}|{r['p']:.5g}|{r['changed']:,}|{r['better']}／{r['same']}／{r['worse']}|")
    add('','每個開局保留同一種子下的全部 102 局成對結果，對 50 群重抽 20,000 次，種子 21041。逐局精確雙尾 McNemar 僅作參考，因為同群可能相關。這是既有開局的配對回歸，無法推論到所有新種子或新玩家。','',
        '### 角色差異','',
        '按 v2.1 相對 v2.0 的升降各取前三，再列出 v2.1 勝場最低的三個對手，重複只列一次。各形態只有 100 局，個別升降僅供排查。','',
        '|對手|v1.9|v2.0|v2.1|對 v1.9|對 v2.0|專屬優先事件|',
        '|---|---:|---:|---:|---:|---:|---:|')
    order=sorted(ranks,key=lambda z:int(z['v20_delta']))
    seen=set()
    for r in order[-3:][::-1]+order[:3]+ranks[-3:][::-1]:
        if r['name'] in seen:continue
        seen.add(r['name'])
        add(f"|{r['name']}|{r['v19']}|{r['v20']}|{r['v21']}|{int(r['v19_delta']):+}|{int(r['v20_delta']):+}|{r['priority']}|")
    add('','[全部 51 種形態](results/ranking.csv) · [5,100 局配對](results/games.csv) · [50 組開局](results/openings.csv)','',
        '## 2　40 局京對大門真人重播','',
        '20261227-020615 場次，京 P1、大門 P2。先用原按鍵與控制器重建 40 局，75,438 幀的狀態、按鍵與決策名全部相符。另從原局切出 80 個前 B、83 個防後下 A 與 79 個投技分岔，共 242 個，逐一核對與 v2.0 的起始雜湊及種子。保留原控制器在分岔前的歷史，新防守層按同一規則初始化。京沿用原按鍵，換邊後不替玩家改方向。各窗口可以重疊，不可相加當成整局傷害。','',
        '|同一批分岔|v1.9 原局|v2.0|v2.1|',
        '|---|---:|---:|---:|',
        f"|第 23–40 局前 B 挨打／77|{a['old_loss6_n']}|{h0['late']['new_loss6_n']}|{a['new_loss6_n']}|",
        f"|前 B 期間合計扣血|{a['old_loss6']}|{h0['late']['new_loss6']}|{a['new_loss6']}|",
        f"|其中背牆挨打／{w['n']}|{w['old_loss6_n']}|{h0['wall']['new_loss6_n']}|{w['new_loss6_n']}|",
        f"|防後下 A 被京下 B 搶斷／83|{j['old_jab_stuffed']}|{h0['jab']['new_jab_stuffed']}|{j['new_jab_stuffed']}|",
        f"|防後下 A 窗口 30 幀受傷／打出傷害|{j['old_loss30']}／{j['old_dealt30']}|{h0['jab']['new_loss30']}／{h0['jab']['new_dealt30']}|{j['new_loss30']}／{j['new_dealt30']}|",
        f"|原投技點抓到／揮空／兩者皆無|37／42／0|35／9／35|{t['new_grab']}／{t['new_miss']}／{79-t['new_grab']-t['new_miss']}|",
        f"|原投技點 30 幀合計受傷|{t['old_loss30']}|{h0['throw']['new_loss30']}|{t['new_loss30']}|",'',
        f"- **前 AB**　80 次京 ACT 236 的當招失血，兩新版逐點一致。後 18 局救回 {a['saved']} 次，原本無傷變受傷 {a['lost']} 次。送出 {a['send_ab']} 次、實際出滾 {a['act51']} 次，同招挨打 {a['lost_on_roll']} 次，換邊 {a['cross_after_ab']} 次。專用反抓送出 {a['punish']} 次，確認扣血 {a['punish_damage']} 次，揮空 {a['punish_miss']} 次。第 39 局 F1104 京前 B，F1113 大門出滾，F1147 送反抓，F1162 抓到，F1202 京血量 93 → 81。",
        f"- **防後下 A**　16 幀內只保留 {j['new_jab']} 次試探，少挨打也少了部分反擊輸出。搶斷限定大門 ACT 80 送下 A 的當下被京 ACT 97 扣血。",
        '- **距離 87 的取捨**　第 36 局 F294 距離 72，v2.0 煞車，v2.1 在 F298 抓到。第 33 局 F1237 距離 87，v2.0 在 F1241 能抓到，v2.1 則停手。兩例都用抓取動作與京的被投動作判斷，40 幀分岔不足以看到整段摔完。',
        '- **新揮空**　六次都由 v2.0 未出投改為 v2.1 揮空。首次不同按鍵前的距離依序為 '+ '、'.join(r['diff_gap'] for r in whiffs)+'。分岔從原抓投前 10 幀開始，26 幀內分別計 ACT 155 和 194。距離只決定是否放行，無法保證對方當幀可投。',
        f"- **連續重播**　另從各局起點改用 v2.1，核對 {z['compared']:,} 幀，新防守層抽選 {z['picks']} 次、更新 {z['observed']} 次。{z['eof']} 局先用完京的原按鍵，沒有補幀或推算真人勝率。",'',
        '[逐點比較](results/human_comparison.csv) · [八處抓投結果改變](results/throw_changes.csv) · [重播核對](human/replay.csv) · [連續重播](human/continuous.csv)','')
    return out,s,impact,priority

def finish():
    out,s,impact,priority=main()
    m=s['metrics'];x=s['extra'];ev=s['evidence'];e=ev[-1]
    def add(*lines):out.extend(lines)
    add('## 3　煞車與防守是否實際生效','',
        'v2.1 沿用 v2.0 的 PPO 權重、收益矩陣、納許策略、貝氏更新和風險上限。本次只調整中立投技煞車與專屬防守的先後順序，沒有重新訓練。日誌沿用原模組的 20 字尾。','',
        f"- **天地返**　距離以送鍵前的水平座標差計。原本在選招階段有風險的天地返，現在還要距離 ≥87 才能攔截。中立裸投或帶氣投的首個拳鍵距離 ≥87 即煞車。≤86 時舊冷卻也不能擋投，已鎖定的連段維持原路徑。共跳過候選 {x['skip']:,} 次、首拳前煞車 {x['brake']:,} 次，最短距離 {x['minimum']}，剛好 87 有 {x['at87']} 次，低於 87 有 {x['under87']} 次。",
        f"- **專屬防守**　辨識到既有角色規則時，優先交回原防守，已發動的閃身仍完成。通用選招讓位 {x['priority']:,} 次，分布在 {x['priority_games']:,} 局、{x['priority_forms']} 種形態。此數只計通用防守原本也有資格抽選的衝突點，並非全部專屬防守次數。最多的分支為 "+'、'.join(f'{k} {n:,} 次' for k,n in priority.most_common(5))+'。','',
        '|版本|抓到 ACT 155|揮空 ACT 194|空抓率|防後下 A|下 A 期間挨打|下 A 期間對手扣血|',
        '|---|---:|---:|---:|---:|---:|---:|')
    for v in versions:
        t=m[v]
        add(f"|{label(v)}|{t['grab']:,}|{t['miss']:,}|{t['miss_share']:.2f}%|{t['jab']:,}|{t['stuffed']}|{t['jab_damage_events']}|")
    add('','空抓率分母為兩種投技 ACT 的進入次數總和，包含所有出招路徑。防後下 A 用 block_2a 分支開始次數，扣血事件取該動作 ACT 80。全角色這裡包含所有對手招式。','',
        '### 通用多段防守、閃身與貝氏更新','',
        '|版本|抽選／其中多段|有效觀測|λ > 0|貝氏實際改選|前 AB 送出／出滾|重超受身送出／出招|專用反抓送出／扣血|',
        '|---|---:|---:|---:|---:|---:|---:|---:|')
    for r in ev:
        add(f"|{label(r['version'])}|{r['picks']:,}／{r['multi']:,}|{r['observed']:,}|{r['adapted']:,}|{r['altered']:,}|{r['6AB']:,}／{r['6AB_fired']:,}|{r['214D']}／{r['214D_fired']}|{r['punish']}／{r['punish_damage']}|")
    add('',
        f"逐筆重建後驗與抽樣，和相同亂數下未帶入歷史的分布相比，記錄當手會改選的次數。v2.1 的最大單欄預期損失 {100*e['risk']:.4f} 個百分點，限制為 4。這是矩陣估值的限制。每場重新初始化，沒有跨局學習。",
        '',
        f"只統計這層發動的指令。前 AB 在 12 幀內進入 ACT 51，其中 {e['6AB_crossed']:,} 次在 46 幀內換邊。重超受身 214D 在 36 幀內進入 ACT 135，實際出招涵蓋 {e['214D_forms']} 種形態。反抓須在 24 幀內進 ACT 155、對手有被投動作並在 90 幀內扣血。即使反抓的抽選機率提高，也不保證對手會進入可投身位。",'',
        f"多段威脅在 {e['multi_forms']} 種形態觸發通用抽選，其中 {e['multi_cover']:,} 次選擇繼續防禦。實際進入前 AB 後有 {e['6AB_hurt_on_act']} 次、重超受身有 {e['214D_hurt_on_act']} 次在原威脅 ACT 期間記錄到大門失血。檢查從送鍵開始，最多 46 幀，遇換招、另一次送鍵或抓取便停止，無法涵蓋對手隨後的追擊。",'',
        '### 第一個不同按鍵','',
        '相對 v2.0，每局只取第一次按鍵不同的時點。表中抓到與揮空只看接下來 26 幀。勝場增減受之後整局決策影響，不能全歸因於第一手。','',
        '|首次差異|局數|抓到 v2.0 → v2.1|揮空 v2.0 → v2.1|最終淨勝差|',
        '|---|---:|---:|---:|---:|')
    for k,text in [('lift_brake_near','舊版首拳煞車，距離 ≤65'),('lift_brake_mid','舊版首拳煞車，距離 66–86'),('lift_skip','舊版選招先攔截'),('brake','新版首拳煞車'),('special','當幀專屬讓位事件')]:
        if k not in impact:continue
        r=impact[k]
        add(f"|{text}|{r['n']}|{r['old_grab']} → {r['new_grab']}|{r['old_miss']} → {r['new_miss']}|{int(r['delta']):+}|")
    all19=[z for z in read(R/'first_by_form.csv') if z['ref']=='v19']
    add('','相對 v1.9，另檢查第一次不同按鍵發生在遠距離煞車的對局。選招時大門還有時間前進，因此選招與出拳前分開看。','')
    for kind,name in [('brake','出拳前煞車'),('skip','選招時放棄追投')]:
        subset=[z for z in all19 if z['kind']==kind]
        def total(col):return nsum(subset,col)
        add(f"- {name}共 {total('n')} 局。26 幀內揮空 {total('old_miss')} → {total('new_miss')}，抓到 {total('old_grab')} → {total('new_grab')}，整局淨勝差 {total('delta'):+}。")
    rows=[z for z in all19 if z['name']=='神樂千鶴']
    gap=nsum(rows,'delta')
    rest=s['difference']['v19']['n']-gap
    add('','### 神樂千鶴的 100 局','',
        f"神樂對局相對 v1.9 淨變化 {gap:+} 勝，其餘 50 種形態合計 {rest:+} 勝。這是賽後拆分，完整比較保留全部 5,100 局。下表按首次按鍵差異分組，沒有成對重打單項改動，尚無法把每局勝負歸因給該次決策。",'',
        '|首次改動|距離|局數|未勝轉勝|勝轉未勝|淨勝差|','|---|---:|---:|---:|---:|---:|')
    for z in rows:
        what={'delay':'防後下 A 改續守','skip':'選招階段取消追投','brake':'出拳前撤銷投技'}.get(z['kind'],z['kind'])
        add(f"|{what}（`{z['old']}` → `{z['new']}`）|{z['min_gap']}–{z['max_gap']}|{z['n']}|{z['plus']}|{z['minus']}|{int(z['delta']):+}|")
    add('','[第一個按鍵差異](results/first_points.csv) · [依角色及分支統計](results/first_by_form.csv) · [距離與專屬判斷](results/arbitration.csv) · [抽選與後驗](results/decisions.csv) · [指令與動作](results/execution.csv)','',
        '## 4　使用範圍與建議','',
        '保留 v2.1 作為可獨立啟動的實戰版，沒有改動 v1.9、v2.0、八神模型及真人原始紀錄，未改預設、未推送。'+('與 v1.9 的區間仍包含零，先不把這次結果當作全面升級的證據。' if s['difference']['v19']['lo']<=0<=s['difference']['v19']['hi'] else ''),
        '',
        '建議下一步先重播神樂距離 25–43 的 30 局，單獨比較防後下 A 和續守。其次再測距離 114–148 的 52 局能否保留追近、只在出拳前煞車。各自固定其餘判斷，避免同時改動兩項。','',
        '[執行說明](README.md) · [事前規格](plan.md) · [版本雜湊](results/frozen.txt) · [實戰程式](live21.py)')
    (B/'summary.md').write_text('\n'.join(out)+'\n',encoding='utf-8')

if __name__=='__main__':finish()
