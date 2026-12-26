from humanstats20 import *
from freeze20 import digest
def load(k):return json.loads((R/(k+'.json')).read_text())
def main():
    a=load('overall');h=load('human_stats');rank=read(R/'ranking.csv');x=h['late'];w=h['wall'];jab=h['jab'];t=h['throw'];ct=h['continuous']
    op={z['group']:z for z in read(R/'opportunities.csv')}
    eq=read(R/'equilibria.csv')
    points=read(R/'human_points.csv')
    ab=a['sends']['6AB'];heavy=a['sends']['214D'];pun=a['sends']['punish']
    p,q=a['side']
    lo,hi=a['ci']
    def row(k):
        u=a[k];v=k=='old';j='v19' if v else 'v20'
        return f"|{'v1.9' if v else 'v2.0'}|{u['W']:,}|{u['L']:,}|{u.get('D',0)}|{u['W']/51:.2f}%|{p[j]}|{q[j]}|{a['old_clock' if v else 'clock_end']}|{a['old_frames' if v else 'frames']:,}|"
    def held(k,name):
        z=a['held'][k]
        return '|'+name+'|'+str(z['n'])+' / '+str(z['forms'])+'|'+ '|'.join(f'{z[v]*100:.3f}' for v in ('cover','ab','heavy','ab_throw','nash','combined'))+'|'
    def matchup(r):
        return '|'+r['name']+'|'+'|'.join(str(int(r[v])) if v!='delta' else f"{int(r[v]):+d}" for v in ('v19','v20','delta','gained','lost','p1_v20','p2_v20','picks','obs'))+'|'
    def matrix(k):
        u=next(v for v in eq if v['key']==k)
        return '、'.join(f"{100*float(u[v]):.2f}%" for v in ('cover','ab','heavy','ab_throw'))
    def top(direction):
        z=sorted((v for v in rank if int(v['delta'])*direction>0),key=lambda v:int(v['delta'])*(-direction))[:3]
        return '、'.join(v['name']+f"（{int(v['delta']):+d}）" for v in z) or '無'
    def group(k,label):
        if k not in op:return ''
        v=op[k]
        return f"|{label}|{v['n']}|{v['old_grab']} → {v['new_grab']}|{v['old_miss']} → {v['new_miss']}|{v['old_loss']} → {v['new_loss']}|{v['old_deal']} → {v['new_deal']}|{int(v['delta']):+d}|"
    v19=100*a['v19']/a['n'];v20=100*a['v20']/a['n']
    inference='區間包含零，沒有足夠證據判定新版整體更強。' if lo<=0<=hi else ('區間完全低於零。這套改動在這批 Level 8 對戰有明顯退步，建議保留 v1.9 為預設。' if hi<0 else '區間完全高於零，本批 Level 8 賽程支持新版較強。')
    j='、'.join(f"第 {z['round']} 局 F{z['point']}" for z in points if z['kind']=='throw' and z['act']=='155' and z['new_grab']=='0')
    six=Counter(int(z['act']) for z in points if z['kind']=='6B' and int(z['round'])>=23 and int(z['new_loss6']))
    out=f"""# 大門 v2.0｜前 AB 反抓、重超受身與多段防禦

**對你後 18 局的 77 次前 B，原局挨打 46 次，新版分岔剩 24 次。全角色對戰則從 {v19:.2f}% 變成 {v20:.2f}%，相差 {a['delta']:+d} 勝。** {inference}

這版保留為獨立實驗入口。v1.9、八神模型與真人原始紀錄均保留，未改預設啟動方式，未推送。

![大門 v2.0 回放與配對結果](results/comparison.png)

## 1　全角色 Level 8 配對

|版本|勝|敗|和|勝率|P1 勝／2550|P2 勝／2550|遊戲時間到|總幀數|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{row('old')}
{row('new')}

- 勝率差 **{a['delta']/51:+.2f} 個百分點**，以 50 個開局為群的 95% bootstrap 區間 [{lo:+.2f}, {hi:+.2f}]。重抽 20,000 次，種子 20041。每群是同一開局延遲下的 51 種形態 × 兩座位，和局計未勝。
- 原本未勝轉勝 {a['gained']} 局，原勝轉未勝 {a['lost']} 局。逐局配對精確雙尾 McNemar p = {a['p']:.5g}，同一種子內有相關性，主要看整群區間。{a['different']:,} 局實際改過按鍵。
- {a['forms'][0]} 種上升、{a['forms'][1]} 種持平、{a['forms'][2]} 種下降。增幅較大有{top(1)}。降幅較大有{top(-1)}。每種 100 局，個別排名僅作診斷。
- AES Level 8 原生 CPU，延遲 150–199，種子 170000–170049。v1.9 使用已存的對照組，v2.0 另跑 5,100 局，逐局核對開局 64 KiB RAM 雜湊、角色、座位、種子、雙版壓縮紀錄雜湊、幀號、最終血量、非勝局存檔。遊戲時間到算正常結算，無程式逾時或缺局。

[逐局對照](results/games.csv) · [分開局統計](results/by_opening.csv) · [全角色排行](results/ranking.csv)

## 2　真人京 40 局重播與同狀態分岔

資料取自 20261227-020615，京 P1、大門 P2。先還原 40 局，75,438 幀的 HP、ACT、X、BCD 計時、持珠、舊版按鍵與動作標籤全部一致。對照 80 個前 B、83 個防後下 A、79 個投技，共 242 個分岔。原局前綴保留 v1.9 的動作鎖、歷史、亂數與舊貝氏計數。每點獨立初始化新增防守層，種子為 (9823＋局號) × 10000＋分岔前已走幀數。京沿用真人原始方向與按鍵，輸入用完就停。

|檢查|原局|v2.0|計算窗口|
|---|---:|---:|---|
|全部 {h['all']['n']} 次前 B 受傷|{h['all']['old_loss6_n']}|{h['all']['new_loss6_n']}|京 ACT 236 持續期間|
|第 23–40 局前 B 受傷|46 / 77|24 / 77|22 次免傷，新增受傷 0 次|
|同組前 B 損血|300 HP|166 HP|減少 44.7%|
|其中大門靠牆受傷|{w['old_loss6_n']} / {w['n']}|{w['new_loss6_n']} / {w['n']}|距世界邊界 ≤64，{w['old_loss6']} → {w['new_loss6']} HP|
|防後下 A 被京下 B 截到|{jab['old_jab_stuffed']}|{jab['new_jab_stuffed']}|原 83 次起手各看前 16 幀，ACT 80 對 97 且掉血|
|下 A 窗口大門損血／京損血|{jab['old_loss30']} / {jab['old_dealt30']}|{jab['new_loss30']} / {jab['new_dealt30']}|起手後 30 幀合計|
|天地返揮空／成功抓住|{t['old_miss']} / {t['old_grab']}|{t['new_miss']} / {t['new_grab']}|原 ACT 194 或 155 出現前 10 幀接手，觀察 26 幀|

**前 AB 接天地返**　在後 77 次，京還在前 B 時新版送出前 AB {x['send_ab']} 次，進入 ACT 51 共 {x['act51']} 次，其中 {x['cross_after_ab']} 次在反抓出手前或出滾後 45 幀內換邊，{x['lost_on_roll']} 次仍吃該次前 B。專屬接投分支出手 {x['punish']} 次，{x['punish_damage']} 次確認抓住並扣血、{x['punish_miss']} 次揮空。一般立回稍後另抓不併入。剩下的 24 次受傷，起手時 {six[7]+six[17]} 次已在 ACT 7／17、{six[194]} 次已在天地返揮空動作，原先承諾的動作會限制補救。

- 第 39 局 F1104 距離 94，原局第二腳扣 6 HP。新版 F1113 出前 AB，F1137 左右 X 交錯，F1147 起搖天地返，F1162 大門 ACT 155、京 ACT 424，F1202 京 HP 93 → 81。大門這次前 B 無傷。
- 第 29 局 F647 距離 98，原局兩腳共掉 12 HP。新版 F656 出滾，F681 換邊，這次抽中的是單純前 AB。其後由原本立回抓到，沒有混進上面的專屬反抓數。

**保守防守的代價**　83 個下 A 窗口只剩 {jab['new_jab']} 個仍在前 16 幀送防後下 A。原本 35 個被下 B 截斷的窗口，前 16 幀總損血 137 → {h['badjab']['new_loss16']}，拉到 30 幀仍有 {h['badjab']['new_loss30_n']} 個受傷。原 42 個揮空避免了 {42-t['repeat_miss']} 個，原 37 個成功保留 {t['retained']} 個。漏掉 {j}。這些是避開原破口的證據，沒有證明每次防後都能確反。

**連續輸入另測**　40 局從開場改用 v2.0，沿用京錄下的原始按鍵，連跑 {ct['compared']:,} 幀。新模組抽選 {ct['picks']} 次、後續觀察 {ct['observed']} 次、{ct['adapted']} 次抽選已有非零貝氏權重。{ct['eof']} 局先用完原始輸入。分岔會改變站位與後續行動，真人也沒有依照新畫面調整。各窗口可能重疊，不能相加推算真人勝率。

[分岔明細](results/human_points.csv) · [還原核對](human/replay.csv) · [分岔逐幀](human/branches.csv.gz) · [連續重播](human/continuous.csv) · [連續逐幀](human/continuous_trace.csv.gz)
"""
    return out,a,h,rank,op,eq,held,matrix,matchup,group

def report():
    out,a,h,rank,op,eq,held,matrix,matchup,group=main()
    ab,heavy,pun=[a['sends'][k] for k in ('6AB','214D','punish')]
    train=[r for f in sorted((B/'train').glob('*.csv')) for r in read(f)]
    trainm=[r for r in train if int(r['multi'])]
    def forms(z):return len(set((r['ch'],r['ex']) for r in z))
    save(R/'solver_check.csv',[dict(tables=len(eq),max_gap=max(float(z['dual_gap']) for z in eq),exec_max_risk=a['max_risk'],sha256=digest(B/'ppo20.pt'))])
    out+=f"""
## 3　新增策略有沒有在 Level 8 出手

|選項|輸入指令|遊戲確認|細節|
|---|---:|---:|---|
|前 AB|{ab['n']:,}|{ab['entered']:,} 次 ACT 51|{ab['crossed']:,} 次換邊，{ab['hurt']} 次在同一招期間掉血|
|重超受身 214D|{heavy['n']}|{heavy['entered']} 次 ACT 135|在 {heavy['forms']} 種形態對局出現，{heavy['hurt']} 次在同一招期間掉血|
|前 AB 後接天地返|{pun['n']}|{pun['contact']} 次確認抓住|{pun['damage']} 次扣血、{pun['miss']} 次揮空，其餘未確認出投|

前 AB 送鍵後查 12 幀。重超受身會先經過 ACT 133，另查到 36 幀，下一次新指令前須見 ACT 135。出滾後到下一指令、抓投或 46 幀為止，依世界 X 符號翻轉判定換邊。同招掉血只追到起手 ACT 離開或這段觀察窗結束。反抓要求 24 幀內出現 ACT 155 且對手進入 400–499，最多追 90 幀確認摔技扣血。送鍵不當成命中。

|全場動作事件|v1.9|v2.0|
|---|---:|---:|
|防後下 A 起手|{a['old_jab']:,}|{a['jab']:,}|
|防後下 A 動作中自己扣血|{a['old_stuffed']}|{a['stuffed']}|
|防後下 A 動作中對手扣血|{a['old_jab_damage_events']}|{a['jab_damage_events']}|
|天地返成功 ACT 155|{a['old_grab']:,}|{a['grab']:,}|
|天地返揮空 ACT 194|{a['old_miss']:,}|{a['miss']:,}|

全場下 A 計所有對手打擊，統計防後分支且 ACT 80 同幀的扣血事件。天地返按進入該 ACT 計一次。兩版戰局長度不同，這些是描述統計。

### 同開局第一次改按

只取雙方歷史完全相同、控制器第一次送出不同按鍵的幀。成功抓投與揮空看接下來 26 幀，損血看 30 幀或提早結束。最右欄含後續所有決策，不能當作單條規則的因果效應。

|首次分歧|局數|抓住|揮空|大門損血|對手損血|整局勝數差|
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(group(k,v) for k,v in [('brake','取消裸投按鈕'),('skip','選招時放棄投'),('delay','防後續守'),('cover','多段防守'),('6AB','前 AB'),('214D','重超受身'),('punish','接投'),('evade','迴避中'),('other','其他或後續')] if k in op)}

[首個改按明細](results/first_points.csv) · [分距離機會成本](results/opportunities.csv) · [招式確認](results/execution.csv)

## 4　收益矩陣、納許解與 PPO

- 每種形態測兩側，訓練開局延遲 108–119，目標距離 58、97、118。6B、3D、5B、5D、6A 加上原防禦資料中可重現的多段招式，依實際 ACT 去重。51 種形態共 {len(train)//16:,} 個狀態、{len(train):,} 筆 FBNeo 分岔。多段樣本 {len(trainm)//16} 個，涉及 {forms(trainm)} 種形態。同一套規則跨角色使用，沒有逐一覆蓋每種角色所有招式。
- 每張表 4 × 4。列依序為防守、前 AB、重超受身、前 AB 接天地返。欄為對手接下段、前進 B 再壓、跳攻、等待。對手在起手後第 26 幀接下一個腳本。以 92 幀或已抓住時等摔完、最長 220 幀評分。分數為 0.5 ＋（大門剩餘 HP − 對手剩餘 HP ＋ 2 × 換邊 − 5 × 揮空）／104，截到 0–1。**這是防守短窗收益，完整回合勝率另由 5,100 局量測。**
- 每個角色形態、招式與距離／速度條件合併兩座位等權樣本，資料不足依序退回相同距離、速度和防禦類型，再到距離速度或全域。雙方零和線性規劃得到 {len(eq)} 張表，最大原始與對偶解差 {max(float(z['dual_gap']) for z in eq):.2e}。京前 B 近距（≤82）的納許配比為 {matrix('0.0.236/slownear')}，遠距為 {matrix('0.0.236/slowfar')}。這是混合前的底座。
- 重新訓練獨立的防守選招 PPO。26 維輸入含距離、動作時機、攻擊層次、多段旗標、四種後續機率與 16 格收益。48、32 個 Tanh 隱藏單元，策略與價值雙頭共 3,029 個參數。每個狀態用均勻先驗及四組合成偏好訓練。每次在實測表抽一個動作與後續欄，使用當次收益、價值基線和裁剪比 0.2，140 輪 × 2,048 次，每輪 4 次迭代、批次 512。種子 2088、202098。此輪訓練的是單步防守選項，原中立、起身及逆向模型權重凍結。

### 未參訓開局

延遲改用 132–143、距離 69／104，接招改為第 22 幀。固定均勻後續分布下，以四個腳本實測值對各策略加權，數字為 100 倍短窗收益。多段和中段可重疊。沒有用這批資料選 PPO 輪次。

|樣本|局面／形態|守|AB|214D|AB 接投|純納許|加 PPO，無歷史|
|---|---:|---:|---:|---:|---:|---:|---:|
{held('all','全部')}
{held('multi','多段')}
{held('mid','含中段')}

### 實戰接線

- 依對手角色、形態、已出現的 ACT 和距離啟動，承諾中的連段、受創及空中狀態優先。多段招若第一段落空，仍按表中後續中段／下段調整姿勢。前 AB 在第 9–21 幀找可動點，重超受身可立即起手。出滾後第 27–43 幀若對手仍在原 ACT、大門可動、無停頓且距離 ≤66，才送 632146C。對裸投在選招與首次按拳前檢查對手起跳、受身、距離、後撤和防禦狀態，保留已承諾的連段。
- 每形態共享距離間的觀察量，對手轉招後依 ACT 記錄下段、再壓、跳攻或連續未出手 15 幀；受創或逾時無法辨認時只折扣。未讀取 CPU 按鍵。折扣 0.85，先驗每類 0.5，平滑量 4，λ 上限 0.45。安全貝氏和 PPO 以 62%／38% 提案，再收回納許底座直到單欄預期損失 ≤0.04。上限適用於估計矩陣，沒有實戰勝率保證。
- {a['forms_used']} 種形態實際進入選招 {a['picks']:,} 次，對應專表 {a['exact']:,} 次，剩餘使用共用表。其中多段 {a['multis']:,} 次，觸及 {a['multi_forms']} 種形態。分別抽中防守、前 AB、重超受身、AB 接投 {a['rows'].get('cover',0):,}、{a['rows'].get('ab',0):,}、{a['rows'].get('heavy',0):,}、{a['rows'].get('ab_throw',0):,} 次。
- 後續有效觀察 {a['obs']:,} 次，{a['adapted']:,} 次抽選 λ 大於零。逐次重建同一亂數與後驗，和無歷史先驗相比 {a['dist_diff']:,} 次機率不同、{a['draw_diff']:,} 次實際抽選不同。與當時純安全貝氏相比，混入 PPO 後有 {a['ppo_diff']:,} 次抽選不同。兩者不可相加，亦不能當成改變勝負的局數。最大預測單欄損失 {a['max_risk']:.8f}。

[收益矩陣](results/payoffs.csv) · [納許均衡](results/equilibria.csv) · [訓練歷程](results/ppo.csv) · [獨立腳本](results/heldout.csv) · [實際抽選與機率](results/decisions.csv) · [觀察](results/observations.csv) · [版本指紋](results/frozen.txt)

## 5　全部角色形態

每列 100 局，左右各 50 局。勝數差以 v2.0 減去 v1.9，依 v2.0 勝數排序。

|角色|v1.9 勝|v2.0 勝|差|轉勝|失勝|P1 勝|P2 勝|抽選|觀察|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(map(matchup,rank))}
"""
    worst=min(rank,key=lambda z:int(z['delta']))
    cases=[z for z in read(R/'first_points.csv') if z['ch']==worst['ch'] and z['ex']==worst['ex']]
    bypass=sum(z['old_action'].endswith('_block') and z['new_action'].startswith('v20_') for z in cases)
    skipped=sum(z['group'] in ('skip','brake') for z in cases)
    b=op['brake']
    note=f"""### 退步集中在哪裡

{worst['name']}下降最多，{worst['v19']} → {worst['v20']} 勝。全程天地返成功 {worst['old_grab']} → {worst['grab']} 次，揮空 {worst['old_miss']} → {worst['miss']} 次，防後下 A 起手 {worst['old_jab']} → {worst['jab']} 次。第一次按鍵不同的 {len(cases)} 局中，有 {bypass} 局原本正由角色專用防守處理，新模組先接手，另有 {skipped} 局第一次分歧是提早放棄投技或收回投技按鈕。

全角色第一個不同按鍵為取消裸投的 {b['n']} 局裡，原版 26 幀內有 {b['old_miss']} 次揮空窗口，也有 {b['old_grab']} 次成功窗口。先保留 v1.9 為預設，下一項測試只改防後與抓投的放行條件，保留角色專用防守優先權，再用相同開局單獨量前 AB 和多段續守的效果。這次同時變更多項，不足以把勝率差全歸因給其中一招。

"""
    out=out.replace('## 2　真人京',note+"""### 哪個距離值得保留煞車

把第一次改按恰好是取消投技按鈕的 1,515 局，依出手前世界 X 距離拆開。表中原本成功／揮空按接下來 26 幀計，另有未出投或被打斷等情況。

|距離|局數|原本成功抓住|原本揮空|新版整局勝數差|
|---|---:|---:|---:|---:|
"""+''.join(f"|{label}|{op[k]['n']}|{op[k]['old_grab']}|{op[k]['old_miss']}|{int(op[k]['delta']):+d}|\n" for k,label in [('brake_close','≤65'),('brake_medium','66–86'),('brake_far','≥87')])+"""
遠距離取消投技最有根據。近距離直接放棄的成功機會偏多。下一版可先只保留 ≥87 的距離煞車，近身恢復原有出手機會，再用單項分岔驗證。這是看過本輪結果後的候選規則，尚未作獨立驗收。

## 2　真人京""")
    inactive='、'.join(r['name'] for r in rank if not int(r['picks']))
    out=out.replace('## 5　全部角色形態',f"""**覆蓋限制**　{inactive}的 100 局各自都沒有進入新選招分支。兩者有腳本驗證，實戰未觀察到這些反應。每種形態的多段樣本與實戰觸發數見排行 CSV。重超受身在真人京的前 B 主分岔沒有實際出招，全角色 CPU 的 89 次動作確認另計。上限檢查使用 0.000001 浮點容許誤差，最大測值高於 0.04 約 0.000000011。

## 5　全部角色形態""")
    (B/'summary.md').write_text(out,encoding='utf8')
if __name__=='__main__':report()
