"""Render the frozen evaluation in Traditional Chinese after both audits."""
from analysis19 import *
from graph19 import plot
def report():
    info,rank=stats()
    main=info['main'];lo,hi=info['ci'];old=info['old'];new=info['new']
    p1,p2=info['sides']
    v=json.loads((R/'validation.json').read_text());j=v['jump'];m=v['mirror'];chain=v['chain']
    g=rows(R/'games.csv');events=rows(R/'contacts.csv')
    choi=rows(R/'choi-20-0.csv')
    assert all((x['tick'],x['switch'],x['frame'],x['result'],x['cost'])==(26,28,31,'block',0) for x in choi[1::2])
    assert all((x['frame'],x['result'],x['cost'])==(31,'hurt',12) for x in choi[::2])
    boss=rows(R/'omega.csv')
    assert len(boss)==12 and sum(z['blocks'] for z in boss if z['branch']=='v19')==11
    conf=info['impact'];resc=info['rescued'];miss=info['no_touch']
    conclusion='區間含零，目前無法確認整體勝率有提升。' if lo<=0<=hi else ('這批開局支持勝率上升。' if lo>0 else '這批開局顯示勝率下降。')
    pairs=rows(R/'mirror_jump_pairs.csv');reg=[z for z in pairs if z['result18']!='hurt' and z['result19']=='hurt']
    if reg:write('mirror_regressions.csv',reg)
    f=info['frames'];clock=info['time']
    w=main['delta'];up=info['up'];down=info['down']
    txt=[f"""# 大門 v1.9｜逆向跳攻換防

**Level 8 的 5,100 局配對結果為 {old['W']:,} → {new['W']:,} 勝，勝率 {old['W']/51:.2f}% → {new['W']/51:.2f}%（{w/51:+.2f} 個百分點）。** 以開局為群的 95% 區間為 [{lo:+.2f}, {hi:+.2f}] 個百分點。{conclusion}

在標準站位的 11,016 組腳本，受創 {j['hurt18']} → {j['hurt19']} 次。實戰中只有 {main['touched']} / 5,100 局真的改按，兩種數字分開解讀。

![換防時機與勝率](results/comparison.png)

## 一、完整控制器與 Level 8

|版本|勝|敗|和|勝率|大門 P1 勝 / 2,550|大門 P2 勝 / 2,550|遊戲時間到|總幀數|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|v1.8|{old['W']}|{old['L']}|{old['D']}|{old['W']/51:.2f}%|{p1['v18']}|{p2['v18']}|{clock[0]}|{f[0]:,}|
|v1.9|{new['W']}|{new['L']}|{new['D']}|{new['W']/51:.2f}%|{p1['v19']}|{p2['v19']}|{clock[1]}|{f[1]:,}|

未勝轉勝 {main['gained']} 局，勝轉未勝 {main['lost']} 局。逐局配對精確雙尾 McNemar p = {info['p']:.5g}。每個開局的 102 局共用決策種子，主要區間將 50 個開局整群抽樣 20,000 次，隨機種子 19041。和局計未勝。51 種形態中 {up} 種上升、{51-up-down} 種持平、{down} 種下降，每種 100 局，角色差異僅供診斷。

以 v1.8 歷史逐局資料為對照。v1.9 用相同 AES 開局、相同 38 種本體與 13 種額外形態、P1 / P2 各半、選角延遲 150–199、種子 170000–170049。全數確認起始 RAM、兩版逐幀檔雜湊、連續幀號、終局血量及勝負。{5100-main['touched']:,} 局無介入，解壓後每幀完全一致。本輪沿用既有單回合評測，遊戲計時結束依血量結算。沒有程式逾時或遺漏局。

[總表](results/overall.json) · [全角色排行](results/ranking.csv) · [逐局配對](results/games.csv) · [結果翻轉](results/flips.csv) · [逐次改按](results/interventions.csv)

## 二、第一次換防回放

共 {main['events']} 次換防事件。每場只取第一次，核對新舊動作序列從同一幀才開始分歧。另用 FBNeo 從原開局重播兩版按鍵，確認改按前完整 RAM 雜湊相同，逐幀比對雙方動作、座標及血量。以該次跳攻 ACT 結束或改按後 20 幀為限，讀 hitstop 與受創、格擋旗標。

|v1.8|v1.9|局數|
|---|---|---:|"""]
    labels=dict(none='未接觸',block='擋住',hurt='受創',other='未分類')
    for pair,count in sorted(conf.items()):
        x,y=pair.split('_');txt.append(f'|{labels[x]}|{labels[y]}|{count}|')
    txt.append(f"""
受創轉格擋的 {resc['n']} 局，終局勝場 {resc['v18']} → {resc['v19']}。兩版首個跳攻都未接觸的 {miss['n']} 局，終局勝場 {miss['v18']} → {miss['v19']}。改按當幀至 +20 幀（遇終局提早結束）合計掉血 {info['losses'][0]} → {info['losses'][1]} HP，此窗口含後續攻擊。即使跳攻未碰到，短暫改按也可能影響走位與後續決策，不能將所有勝負翻轉都歸給格擋成功。

[首個分歧的 RAM 與接觸核對](results/contacts.csv)

**為什麼防守改善了，總勝場卻沒增加？** 有 5 局的第一次換防把受創變成格擋，其中對重 D（#1188）與安迪（#1946）由敗轉勝，對不知火舞（#1971）由勝轉敗。另有 57 局兩版當下都沒接觸，最後卻少了 1 勝。兩組的淨勝場剛好抵銷。這是配對結果的分解，後續行動也隨局面改變，無法把單一格擋當作決定勝負的唯一原因。

蔡寶奇的標準跳攻測試從 8 次受創降到 0 次，正式對戰卻從 91 勝變成 90 勝。唯一由勝轉敗的 #1571 在 F2922 首次改按，兩版都擋住了。這和原先 F31 的小跳 D 測試是不同的開局。

## 三、換邊時機與左右驗證

用另外的選角延遲、12 種距離與 9 組未參與訓練的跳攻時機，在每種形態、每側測 108 組。攻擊前靜止，攻擊期間請求站防，兩臂都走 v1.8 的防守層，新版再走實戰 Cross。記錄直到首個接觸或攻擊結束，無接觸獨立列計。標準開局的 {j['triggered']:,} 次判斷中有 {j['changed']:,} 次實際改按，{j['forms_saved']} 種形態至少救回一次格擋。{j['side_forms_crossed']} / 102 個「形態 × 座位」都觀察到跨身。

|配置|座位|大門初始位置|腳本|原軌跡跨身|受創 v1.8|受創 v1.9|受創轉格擋|受創轉無接觸|新增受創|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|""")
    for flip in (False,True):
        for z in rows(R/('mirror_by_side.csv' if flip else 'by_side.csv')):
            left=('左' if z['side']==int(flip) else '右')
            txt.append(f"|{'交換站位' if flip else '標準'}|P{z['side']+1}|{left}|{z['n']}|{z['crossed']}|{z['hurt18']}|{z['hurt19']}|{z['save']}|{z['evade']}|{z['regress']+z['new_hit']}|")
    txt.append(f"""
標準組共有 {j['crossed']} 次在首次接觸或測試結束前，對手 X 穿越大門 X。限定這批，受創 {j['cross_hurt18']} → {j['cross_hurt19']} 次，其中 {j['cross_save']} 次改為格擋。另有角色中心尚未越過、攻擊判定已接觸的情形，故全體受創數高於跨身子集。以原軌跡首次左右交換作基準，改按提前中位數 {j['median_lead_to_cross']:.0f} 幀。成功從受創改為格擋時，比原接觸時間早中位數 {j['median_save_lead_to_hit']:.0f} 幀。

標準組 {j['save']} 次受創轉格擋、{j['evade']} 次受創轉無接觸。原本能擋住的 {j['block18']} 次中，{j['kept']} 次仍格擋，{j['bypass']} 次未接觸，{j['regress']} 次反而挨打。總損血 {j['loss18']} → {j['loss19']} HP。

補測在每個座位先用空跳換邊，再走到同組目標距離。合計受創 {m['hurt18']} → {m['hurt19']} 次，新增受創 {len(reg)} 次。換位後仍要分 P1、P2 看結果。起步與位置取整可能不同，這組是方向診斷，沒有併入原測試分母。
""")
    txt.append('兩種站位的改善都集中在大門 P2。大門 P1 的舊版在兩批合計只失守 2 次，改善空間很小。位置交換後有 1 次原本可擋的跳攻變成受創，見[例外明細](results/mirror_regressions.csv)。觀察到座位差異，仍無法單憑這兩組測試斷定是遊戲內判定順序所致。')
    for z in reg[:5]:
        txt.append(f"- {z['name']}，大門 P{z['side']+1}，初距 {z['actual']}，{z['jump']} {z['key']}，F{z['switch']} 改按，F{z['frame19']} 損失 {z['loss19']} HP。")
    txt.append("""
[51 種形態的時機表](results/timing_by_character.csv) · [標準組逐筆](results/jump_pairs.csv) · [交換站位逐筆](results/mirror_jump_pairs.csv) · [按鍵分組](results/by_button.csv)

## 四、固定延遲與 PPO

只取觸發換防判斷的局面，用相同模擬器狀態分岔，隔離水平換防。以下固定延遲從首次觀測到換防訊號起算，舊規則依當下左右位置按後。訓練完成才重跑這組固定延遲，沒有用它選模型。

|做法|擋住|受創|無接觸|受創轉格擋|格擋轉受創|損失 HP|
|---|---:|---:|---:|---:|---:|---:|""")
    for s,z in zip(['原方向規則','立即','等 1 幀','等 2 幀','等 3 幀','等 4 幀','PPO'],rows(R/'timing_options.csv')):
        txt.append(f"|{s}|{z['block']}|{z['hurt']}|{z['none']}|{z['saved']}|{z['lost']}|{z['cost']}|")
    txt.append(f"""
剩下 {v['timing']['miss']} 次受創都選了保留舊方向。在固定延遲分岔裡，{v['timing']['recoverable']} 次至少存在一個能擋住的時機。這批漏防優先檢查短距離反轉的判斷，並保留正面誤防的成本。直接一律提前反向會破壞原本可擋的情境。

[固定延遲對照](results/timing_options.csv) · [未擋住的逐例與可行時機](results/residual.csv)

## 五、回歸與模型

- 蔡寶奇小跳 D，P2 初距 89。F26 選擇再等兩幀，F28 換防，F31 由掉 12 HP 改為格擋。3 個腳本的起跳相同，只有下 B 延遲不同。延遲 26 幀時，F57 的第二招也擋住。
- 原 816 組連防，受創 {chain['hurt18']} → {chain['hurt19']} 次，其中需要第二次格擋的 {chain['n_chain']} 組保住 {chain['kept']} 組。Ω 路卡爾 5 組 ACT 159 雙踢加 1 組 ACT 115 掃腿，11 次接觸全部擋住，無損血。
- 只重訓換防時機 PPO。v1.8 的姿勢選擇、攻擊、中立 PPO、納許與貝氏設定都凍結。訓練兩批共 28,152 組腳本，5,433 個機會各量測 6 個選項。從真實分岔回饋取樣，模型每次只使用當次抽到的回饋。格擋 +1、受創 −1、無接觸 0，選擇換防再扣 0.10。可挽救失守局面提高抽樣權重。
- 12 個輸入描述有向距離、相對移速、高度、落勢、動作經過幀數、估計跨身時間、目前防禦與跳攻分類。雙層 48、32 個 Tanh 單元，6 個策略輸出與 1 個價值輸出，共 2,423 個參數。種子 19098，160 次更新，每次 4,096 次抽樣、4 輪、512 一批，PPO 裁剪 0.2。實戰只用當下和過去的 RAM，保留招式、連段、受創與已承諾的動作。
- 啟動入口與批次對戰都接到 live19.Live。16 項測試與入口檢查通過。凍結清單與 v1.8 的依賴均重新檢核，未修改 v1.8。

[訓練曲線資料](results/training.csv) · [模型](timing19.pt) · [蔡寶奇](results/choi-20-0.csv) · [連防](results/sequences.csv) · [頭目](results/omega.csv) · [凍結清單](results/frozen.txt)

## 附表　全角色 Level 8 排行

|形態|v1.8 勝|v1.9 勝|增減|未勝轉勝|勝轉未勝|改按局數|腳本受創 舊 → 新|
|---|---:|---:|---:|---:|---:|---:|---:|""")
    for z in rank:txt.append(f"|{z['name']}|{z['v18']}|{z['v19']}|{z['delta']:+d}|{z['gained']}|{z['lost']}|{z['touched']}|{z['probe_hurt18']} → {z['probe_hurt19']}|")
    (B/'summary.md').write_text('\n'.join(txt).replace('jump D，F33','一般跳 D，F33')+'\n',encoding='utf-8')
    plot()
    print(info)
if __name__=='__main__':report()

