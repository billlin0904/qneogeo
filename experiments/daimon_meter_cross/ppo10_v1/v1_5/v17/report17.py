"""Produce the Traditional Chinese paired report from the verified summaries."""
from compare17 import *
from profiles17 import read
from schema17 import form
from verify17 import tests
def write():
    tests()
    T,forms=compare()
    bank=json.loads((B/'jump17.json').read_text())['bank']
    a,b=T['base'],T['v17']
    lo,hi=T['ci'];pos,neg=T['changes']
    pulse=read('table');check=read('check')
    assert len(check)==816
    def summary(x,n):
        return f"| {n} | {x['W']} / {x['L']} / {x.get('D',0)} | {x['W']/51:.2f}% | {x['left']} | {x['right']} | {x['all_tenchi']} | {x['all_hell']} | {x['timeout']} | {x['frames']:,} |"
    def line(x):
        return f"| {x['name']} | {x['old']} | {x['new']} | {x['delta']:+.0f} | {x['up']} / {x['down']} | {x['old_links']} → {x['new_links']} | {x['triggers']} / {x['observations']} | {x['new_only_links']} |"
    def script(label,zh):
        cnt=[sum(x['complete'] for x in pulse if x['row']==row and x['reply']==label) for row in ('early','late')]
        return f'| {zh} | {cnt[0]}/204 | {cnt[1]}/204 |'
    script_lines='\n'.join(script(*x) for x in zip('idle crouch retreat walk hop jab roll'.split(),['原地','蹲防','拉後','前走','前跳 D','搶輕拳','前滾']))
    if lo>0:judgment='這批配對開局支持 v1.7 的勝率提高。'
    elif hi<0:judgment='這批配對開局顯示 v1.7 的勝率下降，保留 v1.6.1 當主版。'
    else:judgment='按開局重抽的區間涵蓋零，這批回歸未證實 v1.7 提高整體勝率。'
    clark=next(z for z in forms if z['cpu']==11)
    rows=[]
    for ch,ex in FORMS:
        pf=bank[form(ch,ex)];st=pf['1']
        a0=pf['0']
        def spec(z):return f"{max(60,min(z['gaps']))}–{max(z['gaps'])}"
        def timing(z):return f"{z['early'][0]}+{z['early'][1]} / {z['late'][0]}+{z['late'][1]}"
        tests_here=[z for z in check if z['ch']==ch and z['ex']==ex]
        counts=[sum(z['complete'] for z in tests_here if z['reply']=='idle' and z['row']==r) for r in ('early','late')]
        rows.append([name(ch,ex),spec(a0),spec(st),timing(a0),timing(st),a0['reach'],st['reach'],*counts])
    with (R/'timings.csv').open('w',newline='',encoding='utf-8-sig') as f:
        cw=csv.writer(f);cw.writerow('對手 無氣距離 有氣距離 無氣早晚 有氣早晚 無氣下A上限 有氣下A上限 早完成數共4 晚完成數共4'.split());cw.writerows(rows)
    profile_lines='\n'.join('| '+' | '.join(map(str,r))+' |' for r in rows)
    order=sorted(forms,key=lambda z:z['delta'])
    highlights='\n'.join(line(z) for z in order[:-4:-1]+order[:3])
    ranking='\n'.join(map(line,forms))
    best=order[-1];worst=order[0]
    title='| 對手 | 舊勝 | 新勝 | 差 pp | 轉勝 / 失勝 | 完整路線舊 → 新 | 新選招 / 觀察 | 新分支接完 |\n|---|---:|---:|---:|---:|---:|---:|---:|'
    attempts=read_file('attempts.csv')
    assert len(attempts)==T['jump_action']
    def funnel(z):
        n=len(z)
        counts=[sum(x[k]>0 for x in z) for k in ('tookD','hitD','hitA','sentHead','hitHead','caught')]
        return [n,*counts]
    total,taken,hitd,hita,sent,headh,grab=funnel(attempts)
    assert sent==T['link_request']
    funnel_table='\n'.join('| '+label+' | '+' | '.join(map(str,funnel([x for x in attempts if x['chosen']==action])))+' |' for label,action in [('早','early'),('晚','late'),('試探','probe')])
    groups=sorted([(funnel([r for r in attempts if a<=r['gap']<=b]),a,b) for a,b in [(60,69),(70,79),(80,89),(90,104)]],key=lambda p:p[1])
    range_table='\n'.join(f"| {a}–{b} | "+" | ".join(map(str,stats))+" |" for stats,a,b in groups)
    text=f"""# 大門 v1.7 全角色回歸

**v1.6.1 為 {T['old']}/5,100（{T['old']/51:.2f}%），v1.7 為 {T['new']}/5,100（{T['new']/51:.2f}%）。新版差 {T['delta']:+.2f} 個百分點，95% CI [{lo:+.2f}, {hi:+.2f}]。** {judgment}

本輪將對克拉克的前跳 D 命中後接下 A、頭上拂、摔技的判斷延伸到全角色。無氣收天地返，有氣收地獄極樂落。原版已有跨角色的前跳 D 命中後續接。新增的是起跳選擇、分角色距離與時間、下 A 後的停手門檻。克拉克的暗轉和衝抓仍以專屬規則辨識，其他角色沒有套用克拉克的 ACT 編號。

## 1　Level 8 實戰

| 版本 | 勝 / 敗 / 和 | 勝率 | P1 勝 / 2550 | P2 勝 / 2550 | 完整接天地返 | 完整接大絕 | 時間到 | 總幀數 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{summary(a,'v1.6.1')}
{summary(b,'v1.7')}

- {T['up']} 局由未勝轉勝，{T['down']} 局由勝轉未勝。逐局精確雙尾 McNemar p = {T['p']:.6g}。同一開局跨角色與座位共用種子，逐局 p 值僅供參考，主要看開局群組信賴區間。
- 51 種形態中有 {pos} 種進步、{neg} 種退步、{51-pos-neg} 種持平。最大增幅之一為 {best['name']}（{best['delta']:+.0f} pp），最大降幅之一為 {worst['name']}（{worst['delta']:+.0f} pp）。克拉克 {clark['old']} → {clark['new']} 勝。各形態只有 100 局，逐角色變化屬探索觀察。
- 同一條完整路線由 {T['old_links']} 次變為 {T['new_links']} 次。新版全部路徑共在 {T['all_link_forms']}/51 種對手身上實際打完。專屬新分支共接完 {T['new_only_links']} 次，覆蓋 {T['new_link_forms']}/51 種，其中天地返 {T['v17_tenchi']} 次、地獄極樂落 {T['v17_hell']} 次。每場可觸發多次。
- 完整路線依對手實際扣血的 ACT 123 → 80 → 209，再確認 ACT 155 或 156 抓到對方、接著被投期間扣血。相鄰上限依序為 35、25、22 幀，中途大門挨打即重置。這是可核對的事件序列，沒有用遊戲連擊數判定無縫連段。中途打死對手而不必摔的情況也不算完整。
- AES 單回合，38 種正常角色與 13 種變體。每種 50 個選角延遲（150–199）× 左右互換，決策種子 170000–170049。5,100 對的起始 64 KiB RAM、角色、變體、座位、種子與開局編號完全相同。每局重置對手記憶。CPU 無外加按鍵。兩版都跑至 KO 或遊戲時間到，按末幀實際 HP 計勝，和局列未勝。表內時間到指遊戲判定，無執行逾時。逐幀檔完成 SHA-256、幀序及終局驗證。重啟後按完成標記續跑，未更換配對。
- 依[預先規格](preregister.md)對 50 組開局等權重抽 20,000 次，每次保留組內 102 對，使用百分位區間，種子 170098。開局池曾用於舊實驗，這是配對回歸。新版同時改變選招與續接，無法單獨歸因於 PPO 或貝氏更新。

### 變動較大的對手

{title}
{highlights}

## 2　逐角色驗證

- 七個目標距離 62、72、80、88、96、104、114，以實機走位到達，記錄真實距離。前跳第一個方向輸入算第 0 幀，D 測 +14、+17、+20。D 實際扣血後下 A 測 +12、+14，各連按 4 幀。每種形態與氣量 42 組，合計 4,284 組有效掃描。泰瑞、裏泰瑞及真吾進場已靠近，另用 252 組先拉開再接近的紀錄取代原三組形態，保留原檔。
- [形態表](results/timings.csv)記錄兩套時間、可選區間與下 A 續接上限。只用早晚兩套均成功的距離取上下界，最小 60。中間為區間推估，並未逐像素掃描。上限取該形態下 A 實測成功距離，遇到更近失敗會下修。下 A 無實際傷害、被防、出現高度差或推離太遠都收手。氣量在下 A 確認時重讀。
- 驗證改用選角延遲 129（大門 P2 對坂崎百合的案例因進場狀態改用 130），大門左右互換，有氣無氣各驗一次。早出手站立靶 204/204 接完，晚出手 194/204。晚出手的 P2 測例中，羅伯特與裏羅伯特在 51、瑪莉、比利與裏比利在 59 停手，各含兩種氣量，共 10 次。拉後 408 次皆未續出頭上拂。受控測試成功不代表 CPU 必定中招。
- [克拉克原片分岔](results/clark.csv)先逐幀重播第 3 局 1,173 幀、第 5 局 1,905 幀，比對 HP、ACT 和距離。分別從 F1174、F1906 以原 40 幀歷史與重新初始化的新版控制器接手。兩次下 A 距離 49，F1252、F1984 均抓到地獄極樂落。第 3 局起跳時無氣，確認時已滿一顆。收招時克拉克剩 5、4 HP，原片同幀為 6、5 HP。這是同局面分岔，沒有宣稱後續逐幀完全相同。

### 建表期間各腳本的完整路線次數

| 對手反應 | 早出手 | 晚出手 |
|---|---:|---:|
{script_lines}

## 3　收益、納許、貝氏與 PPO

1. 51 形態 × 有氣／無氣，共 102 張 5×7 矩陣。列為蹲守、站 D、跳 D 接下 A 試探、早出手完整路線、晚出手完整路線。七種反應各跑 P1 和 P2，目標距離 80。每格兩側平均，共 7,140 條實機分岔。大門 P2 對泰瑞兩種形態的測例偵測到進場殘留 CPU 指令，開局 117 改用 118。修正後另起程序重跑 7,140 條，六份 CSV 與原表逐位元相同。
2. 局部收益為 0.5 +（造成傷害 − 自身損血 − 3 × 淨消耗氣珠）/ 104，限制在 0–1。通常觀察 126 幀，抓到後延長至 300 幀或 KO。3 HP 為這次選用的耗氣成本。這是短期交換分數，與 5,100 局終局勝率分開解讀。每格樣本少，沒有把矩陣當作勝率校準值。線性規劃逐表最大化最差列混合收益，驗證對手對偶及機率和，最大對偶落差 {max(s['gap'] for z in bank.values() for s in (z['0'],z['1'])):.3g}。
3. 依當下動作觀察七類反應，未知與受創只折扣。先驗 0.5、折扣 0.85、平滑 4、混合上限 0.45。先做安全貝氏更新，再混合 60% 安全分布與 40% PPO，最後以 0.04 單欄預期損失預算投影。實戰 {T['forms_picked']}/51 種對手有選招，{T['forms_obs']}/51 種有有效觀察。共 {T['triggers']} 次抽選、{T['observations']} 次明確更新、{T['censored']} 次只折扣、{T['adapted']} 次抽選時 λ 大於零。同一亂數下貝氏分布相對納許改選 {T['bayes_change']} 次，最後混入 PPO 相對納許改選 {T['final_change']} 次，最大單欄損失 {T['peak']:.5f}。
4. 重新訓練跳 D 戰術層的單步 PPO，保留舊版中立與防守模型。26 個輸入、48 和 32 個隱藏單元、五個動作與一個價值輸出，3,062 個參數。種子 170981，120 輪 × 1,536 筆，四次更新、批次 384、裁剪 0.2、Adam 學習率 0.0013。由已測分岔抽取回報，以不同先驗樣本檢驗，策略期望局部收益 0.5923 → 0.7076。共用同一張收益表，不能視為獨立對戰勝率。
5. 新分支實際選擇蹲守 {T['guard']}、站 D {T['stand_d']}、試探 {T['probe']}、早出手 {T['early']}、晚出手 {T['late']} 次。進入下 A 後的 ↘C 排程 {T['link_request']} 次，檢查前一幀 ACT 80 實際命中，零次沒命中就接。9 項測試通過，含原反制層檢查。未修改八神、未合併主分支。

### 實戰中最常斷在哪裡

[逐次起跳指令](results/attempts.csv)記錄新增策略選擇跳 D 的 {total} 次機會。{taken} 次（{taken/total:.1%}）在跳 D 造成傷害前或同幀自己先掉血，{hitd} 次（{hitd/total:.1%}）跳 D 造成傷害。下 A 有 {hita} 次命中，啟動頭上拂 {sent} 次，其中 {headh} 次頭上拂造成傷害。{grab} 次確認抓到，最終含投技扣血的次數見總表。前段接近時容易被打斷，後段則可用命中與距離確認收手。

| 出手 | 抽中 | 先掉血 | 跳 D 中 | 下 A 中 | 啟動頭上拂 | 頭上拂中 | 抓到 |
|---|---:|---:|---:|---:|---:|---:|---:|
{funnel_table}

| 起跳指令距離 | 抽中 | 先掉血 | 跳 D 中 | 下 A 中 | 啟動頭上拂 | 頭上拂中 | 抓到 |
|---|---:|---:|---:|---:|---:|---:|---:|
{range_table}

計數從發出跳躍指令起算，含起跳前已被截斷。HP 降低包含削血，同幀相殺可能兩邊都算。試探只接到下 A。各路線和距離由策略選擇，這些數字無法單獨證明某個距離必然較好。

### 實戰判讀與建議

- 新版在 P1 少贏 {a['left']-b['left']} 局，在 P2 少贏 {a['right']-b['right']} 局。較大的退步出現在 P2。左右啟動的時機不同，光靠站立靶驗通無法保證 CPU 實戰勝率。
- 距離 60–69 抽中 {groups[0][0][0]} 次，先掉血 {groups[0][0][1]} 次（{groups[0][0][1]/groups[0][0][0]:.1%}）。90–104 抽中 {groups[-1][0][0]} 次，先掉血 {groups[-1][0][1]} 次（{groups[-1][0][1]/groups[-1][0][0]:.1%}）。不同形態能進入的距離帶不同，不能由此直接斷言往後站就能多贏。
- 這張矩陣的七種反應沒有涵蓋所有 CPU 對空、指令投與特殊技。優先保留命中後的確認，下一次只改中立起跳條件。用相同存檔把「主動前跳」和「觀察到對手明確衝抓或收招再跳」做配對比較，特別核對 P2 與近距離。先不要以本批勝率挑角色直接部署。

## 4　全形態排名

每個形態 100 局，勝場數等於勝率百分數。新選招與觀察只統計新增的跳 D 戰術分支。

{title}
{ranking}

## 5　距離與時機

早晚欄顯示「跳後幾幀按 D + D 命中後幾幀按下 A」。下 A 上限為命中確認時的中心距離，與起跳距離不同。最後兩欄是雙座位及兩種氣量，各 4 次。

| 對手 | 無氣起跳 | 有氣起跳 | 無氣早 / 晚 | 有氣早 / 晚 | 無氣下 A 上限 | 有氣下 A 上限 | 早成功 | 晚成功 |
|---|---|---|---|---|---:|---:|---:|---:|
{profile_lines}

[逐形態排名](results/ranking.csv) · [基準逐局](results/games_base.csv) · [新版逐局](results/games_new.csv) · [基準連段](results/links_base.csv) · [新版連段](results/links_new.csv) · [納許均衡](results/equilibria.csv) · [訓練曲線](results/ppo.csv) · [重現方法](README.md)

每局原始輸入、逐幀狀態及未勝開局存檔留在本機 runs/base 和 runs/new，依四位數編號查找。遠端保存逐局摘要、逐次連段、檢查雜湊和實驗程式。
"""
    (B/'summary.md').write_text(text,encoding='utf8')
if __name__=='__main__':write()



