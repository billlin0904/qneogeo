"""Produce the Traditional Chinese report after the paired and boss audits."""
from analysis18 import *
from details18 import boss,sequence_table,exceptions
from table18 import export,plot

def report():
    stats,ranks=summarize()
    g=rows(R/'games.csv');meta=json.loads((R/'training.json').read_text())
    stat=export();bosses=boss(g);same=sequence_table();plot(stats,ranks);exceptions(g)
    a,b=stats['outcomes'];w=stats['main'];lo,hi=stats['ci']
    origin=rows(R/'omega.csv')
    assert len(origin)==12 and sum(z['damage'] for z in origin if z['branch']=='v17')==23
    assert not any(z['damage'] for z in origin if z['branch']=='v18')
    assert w['touched']==w['n']-stats['first'][-1]['n']
    cl='這批配對開局支持勝率提升。' if lo>0 else ('這批配對開局顯示勝率下降。' if hi<0 else '區間涵蓋零，勝率差仍不確定。')
    inc=stats['improve'];dec=stats['regress'];s1,s2=stats['split']
    top=max(ranks,key=lambda x:x['delta_pp']);bottom=min(ranks,key=lambda x:x['delta_pp'])
    omega=next(z for z in ranks if (z['ch'],z['ex'])==(36,1))
    sb=meta['start'];end=meta['end']
    r=rows(R/'sequences.csv')
    misses={z['ch'] for z in r if z['new_hits']>0}
    assert misses=={20} and stats['leaks']==3
    parts=[f"""# 大門 v1.8｜上中下段與多段防守

**Level 8 配對回歸共 5,100 局。v1.7 為 {w['v17']:,} 勝（{w['v17']/51:.2f}%），v1.8 為 {w['v18']:,} 勝（{w['v18']/51:.2f}%），相差 {w['v18']-w['v17']:+d} 勝、{w['delta_pp']:+.2f} 個百分點。** 開局群組 95% 信賴區間為 [{lo:+.2f}, {hi:+.2f}] 個百分點。{cl}

## 1　全角色配對回歸

|版本|勝|敗|和|勝率|大門 P1 勝 / 2550|大門 P2 勝 / 2550|遊戲時間到|總幀數|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|v1.7|{a['W']}|{a['L']}|{a.get('D',0)}|{a['W']/51:.2f}%|{s1['v17']}|{s2['v17']}|{stats['time'][0]}|{stats['frames'][0]:,}|
|v1.8|{b['W']}|{b['L']}|{b.get('D',0)}|{b['W']/51:.2f}%|{s1['v18']}|{s2['v18']}|{stats['time'][1]}|{stats['frames'][1]:,}|

從未勝變勝 {w['gained']} 局，從勝變未勝 {w['lost']} 局。逐局精確雙尾 McNemar p = {stats['p']:.6g}，同一開局的角色及座位共用隨機種子，主要判讀採 50 個開局群組重抽 20,000 次（種子 18041）。和局計未勝。

51 種形態有 {inc} 種提升、{51-inc-dec} 種持平、{dec} 種下降。最大增幅之一為{top['name']}（{top['delta_pp']:+.0f} 勝），最大降幅之一為{bottom['name']}（{bottom['delta_pp']:+.0f} 勝）。每形態 100 局，分角色結果供探索。

[全角色比較圖](results/comparison.png) · [排名與勝負轉換](results/ranking.csv) · [逐局配對](results/games.csv) · [逐次改按](results/interventions.csv)

## 2　最終頭目的第二腳

Ω 路卡爾的 100 局從 {omega['v17']} 勝變成 {omega['v18']} 勝。另將兩版所有 200 局重播，核對每幀血量、動作與 X 座標。下表限定 ACT 159 在 +7 幀確認第一腳格擋，且同一 ACT 在 +37 幀發生第二次接觸。以遊戲的停頓與接觸旗標區分受創及格擋。

|版本|首腳擋住|第二腳有接觸|第二腳擋住|第二腳受創|其他|第二腳扣血合計|
|---|---:|---:|---:|---:|---:|---:|"""]
    for s in bosses:parts.append(f"|{s['arm']}|{s['first']}|{s['second']}|{s['block']}|{s['hit']}|{s['unknown']}|{s['damage']} HP|")
    parts.append('\n放寬到所有 ACT 159 第 +37 幀的接觸，包含第一腳已受創、來不及切換的局面。')
    for z in bosses:
        parts.append(f"\n- {z['arm']} 擋住 {z['all37_block']} 次、被打中 {z['all37_hit']} 次、未分類 {z['all37_other']} 次。")
    parts.append(f"""
兩版戰局會隨選擇改變，以上接觸次數可不同。另以原通關片相同的五個動作起點載入新控制器，兩版均重置控制器記憶、補齊 40 幀起始觀測。v1.7 五次均吃第二腳，合計掉 23 HP。v1.8 在擋完第一腳後切站防，五次均擋住兩腳，共掉 0 HP。另測 ACT 115 掃腿，兩版都無傷。這 6 次短分岔與正式回歸分開計算。

[原片分岔](results/omega.csv) · [頭目接觸明細](results/omega_contacts.csv)

## 3　判定表與實戰接線

依 38 個正常角色、13 個變體分開量測。每次從相同局面分別站防與蹲防。若前一段成功擋住，從擋住後的狀態再分岔。動作碼變更時重置段次。量測以 hitstop 新起點、接觸旗標、格擋 ACT 交叉判定，削血不直接算成受創。未接觸或蹲姿躲過的招式不能只憑掉血與否判段。獨立開局內共 {stat['tested']:,} 筆成對測試，{stat['confirmed']:,} 筆取得能分類的兩側接觸。

|類別|站防|蹲防|實戰表筆數|操作|
|---|---|---|---:|---|
|上段|擋住|擋住|{stat['upper']:,}|維持既有姿勢|
|中段|擋住|受創|{stat['mid']}|需要站防|
|下段|受創|擋住|{stat['low']}|需要蹲防|

共 {stat['entries']:,} 個「形態、ACT、段次」組合，{stat['active']:,} 筆有至少兩筆一致配對而啟用。{stat['ambiguous']} 筆結果衝突、{stat['single']} 筆僅一筆證據、{stat['missing']:,} 筆未取得可分類接觸，全部沿用 v1.7。重複樣本可能來自同一種起手，門檻不代表獨立統計信心。ACT 159 第一段有姿勢結果衝突，保留舊版蹲防，第二段 29 次同判中段才切站防。

每種形態都有上、中、下段紀錄。{stat['multi_forms']} 種形態另有同 ACT 連續多段證據，共 {stat['multi']} 筆第二段以後的判定。大門、坂崎百合及裏版、坂崎琢磨、裏不知火舞未取得同 ACT 多段的足夠證據。這些形態同樣驗證了跨 ACT 的連續防守。此表涵蓋測過的招式，不宣稱已窮舉所有招式、距離與派生。

[繁中判定表](results/defense_table_zh.csv) · [實戰查表資料](defense18.json) · [跨招連防表](results/strings_zh.csv)

## 4　重新訓練防守 PPO

本版獨立重訓站防／蹲防二選一的單步戰術 PPO，沿用 v1.7 的進攻、反制、起身、納許與貝氏模組。8 維輸入包含該段的三種配對比例、支持度、是否後續段、相對高度、水平距離與原姿勢。共享 24、16 維 Tanh 隱層，策略及價值兩頭共 {meta['params']} 個參數。固定種子 {meta['seed']}，110 輪，每輪 1,536 次抽樣，4 次更新遍歷、批次 384，裁切 0.2，Adam 學習率 0.0025。必須換姿勢時格擋 +1、受創 −1。兩姿勢都能擋時沿用姿勢 +1，換姿勢 +0.75。

P1 表與 P1 腳本／CPU 接觸資料提供 {meta['train']:,} 個訓練情境，含原姿勢雙向展開。P2 保留檢查使用 P1 表，兩種原姿勢展開後，需指定防向者的正確數從 {sb[1]:,}/{sb[2]:,} 提升至 {end[1]:,}/{end[2]:,}（{100*end[1]/end[2]:.2f}%）。這是有表可查時的姿勢選擇，不能視為實戰格擋率。實戰表彙整雙側證據，當 PPO 與表中必要姿勢一致、距離及時間符合才修正。這次只比較整套 v1.8，未隔離查表與 PPO 各自的因果貢獻。

[訓練曲線數據](results/ppo.csv) · [權重](guard18.pt) · [實戰控制器](live18.py)

## 5　實際改按與剩餘漏洞

{stats['active_forms']} 種形態共 {w['touched']:,} 局改按。中段改站防 {w['mid']:,} 次，下段改蹲防 {w['low']:,} 次，其中 {w['follow']:,} 次位於第二段或以後。每段只記第一次更正。逐局核對第一次按鍵分歧之前的兩條軌跡完全一致。從第一次分歧起，至原動作結束或最多 45 幀，大門少掉血 {w['less']} 局、多掉血 {w['more']} 局、相同 {w['touched']-w['less']-w['more']} 局，合計損血 {w['cost17']:,} → {w['cost18']:,} HP。這是短窗血量差，含削血，兩臂分開計算動作結束，後續行動可能已不同。

|首次改按類型|局數|局部少扣血|局部多扣血|未勝轉勝|勝轉未勝|
|---|---:|---:|---:|---:|---:|""")
    for lab,x in zip(['改站防','改蹲防','其中第二段或以後','無改按'],stats['first']):
        parts.append(f"|{lab}|{x['n']}|{x['less']}|{x['more']}|{x['gained']}|{x['lost']}|")
    parts.append(f"""
另以固定站防請求對照防守模組，{stats['seq']} 組獨立腳本中 {stats['paired']} 組有第一招擋住、第二招確實打穿固定站防。v1.8 在這 {stats['paired']} 組均擋住兩招，當中 {same} 組的兩招 ACT 均相同。其餘包含揮空、未出第二招等情境。全部腳本還有 {stats['leaks']} 次受創，都是蔡寶奇同一種跳 D 起手的不同後接延遲。另做方向分岔，在第 31 幀接觸前 3 幀反向可擋，提前 1–2 幀仍掉 12 HP。下一步優先測跨身跳攻的防守方向切換。此發現未用於本次調參。

[連防測試](results/sequences.csv) · [蔡寶奇換邊分岔](results/choi.csv) · [首次分歧](results/first_decision.csv) · [改按後多扣血的個案](results/exceptions.csv)

## 6　全角色成績

|形態|v1.7 勝|v1.8 勝|增減|改按局數|改站防次數|改蹲防次數|後續段改按|
|---|---:|---:|---:|---:|---:|---:|---:|""")
    for x in ranks:parts.append(f"|{x['name']}|{x['v17']}|{x['v18']}|{x['delta_pp']:+.0f}|{x['touched']}|{x['mid']}|{x['low']}|{x['follow']}|")
    parts.append("""
## 7　可重現性

正式跑新版本 5,100 局，對照既有 v1.7 同賽程逐幀檔。每形態 50 個開局 × 大門左右各一次，選角延遲 150–199，決策種子 170000–170049，CPU 無外加按鍵。每局均檢查起始 64 KiB RAM 雜湊、座位、形態、種子、逐幀檔 SHA-256、幀序、終局與未勝存檔。遊戲時間到屬正常結算。訓練及受控量測使用 100–149 範圍內的獨立開局。歷史賽程已重用，尚需另以新開局驗證泛化。

[啟動與重現](README.md) · [預定比較規格](plan.md) · [凍結檔案](results/frozen.txt) · [統計摘要](results/statistics.json)
""")
    (B/'summary.md').write_text('\n'.join(parts),encoding='utf8')
    print(w,lo,hi,stats['p'],bosses)
if __name__=='__main__':report()
