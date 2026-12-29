# 神樂、大門、八神的勝率回看

先打開每次對戰的 `winrate/turning_points.html`。選「完整逆轉」從勝方最後一次落後最多時開始回看，最多在追分第一擊前保留 149 幀，持續到終局。選「最後反超」只看改變領先的攻防。金線是原始逐幀估計，箭頭只連接選段起訖。可以點幀號暫停定位、點曲線跳轉或切半速。沒有影片時仍保留幀號與勝率曲線。文字摘要與結構化事件分別存為 `turning_points.md` 和 `turning_points.csv`。

- [第 5 局大門從 43 比 104 反攻](reports/duel/turning_points.html#5)　F1352 留在谷底，F1501 頭上揮擊開始追分，F2059 超大外割反超，F2422 跳 D 收尾。
- [第 11 局神樂 09:43 被擋](reports/chizuru/turning_points.html#11-1560)　先看玉響被擋後近 C 掉 20 HP，再看另一次遠距玉響掉 22 HP。兩筆分岔以各自原局的狀態獨立起算，不能相加當成保證省下的血量。

神樂實戰另外記錄 `contacts.csv`。僅在對手 ACT 26–38、連擊為零、雙方同時停頓時記一次格擋。每次取後續 75 幀內的第一次血量變化，排除再次格擋、削血、相殺及神樂先得手的片段。這會漏掉部分單邊停頓的攻擊。卡片只在有同局面測試時列出分岔結果，前 AB 是前 AB 3 幀後防守。對手仍由 Level 8 CPU 即時反應。

舊版家用單人神樂錄影可執行 `python guard_audit.py <對局目錄> <新檢核目錄>`。程式從開機按原按鍵重播，逐幀核對 HP、ACT、距離、連擊與氣珠，在被擋後第一個新決策點比較原局及三種防守。只對原選擇接下來 90 幀內失血的分支計算，不能拿這些樣本估算整體防守勝率。詳見[檢核](reports/chizuru/audit/summary.md)。

以真正的血量領先換手為準。初次取得領先與追平都不算反超，只有日後未再落後的那一次才算最後反超。未完成、平手局不列決勝點。最大變化從勝方最大落後時起算，找 180 幀內最有利於勝方的一段。這和最後反超可能是不同攻防，也可能是同一段。命中時的動作代碼未必等於起手動作。判定某一手有沒有更好的替代選擇，還需要固定起始局面進行分岔驗證。

[大門與八神決勝回看](reports/duel/turning_points.html) · [神樂決勝回看](reports/chizuru/turning_points.html) · [大門對神樂](reports/daimon/turning_points.html) · [八神對真人京](reports/iori/turning_points.html)

## 上一次錄影

- [第 3 局 F1306 百合折分岔](R03/summary.md)　原局一擊，變更落地判定後五擊。
- [雙 AI 十局](reports/duel/drops.md)　大門 18 段、八神 23 段，另有一個百合折漏接候選。
- [神樂 v0.3+R 十一局](reports/chizuru/drops.md)　17 段。對東丈決勝局從影片 09:42.483 開始回看。
- [大門對神樂十局](reports/daimon/drops.md)　15 段，對手為原生 CPU。
- [八神對真人京四十局](reports/iori/drops.md)　183 段。逐幀估計來自該系列原有的 contact.pt 紀錄，沒有對應影片時間碼。

舊檔重建含分岔結果的頁面可用 `python fight_review.py <對局目錄> --audit <檢核目錄> --out <新回看目錄>`。

## 後續實戰

從專案根目錄使用以下入口，每次結束都會自動分析。舊版凍結入口保留作重現用，直接跑那些舊檔不會有這次的新功能。

```powershell
./training/winrate_review/Play.ps1 duel
./training/winrate_review/Play.ps1 chizuru
./training/winrate_review/Play.ps1 daimon
./training/winrate_review/Play.ps1 human-daimon --rounds 10
./training/winrate_review/Play.ps1 iori --rounds 10
```

雙 AI 使用專屬打法 v5 的十局賽程和雙視角曲線。神樂使用 v0.3+R，首關避開鏡像。大門單人使用 v2.1。真人入口由 1P 京對戰 2P 大門或八神，沿用原本的人機面板。加上 `--check` 可檢查啟動相依而不開局。

除了決勝關鍵，每次還會在新場次的 `winrate/` 產生四份診斷檔案。

|檔案|用途|
|---|---|
|drops.md|分角色依跌幅排序，先看第一欄的局號與對手，再看回看起點|
|drops.csv|首跌前一幀、首跌、低點、低點後 30 幀的動作，以及各扣血幀、雙方 HP 與影片幀|
|winrate.csv|實戰逐幀的原始機率 raw、結算顯示值 shown、ACT、按鍵和距離。雙 AI 每幀有兩筆|
|missed.csv|八神 ACT 183 打中後，45 幀未追加傷害且未挨打，落地 ACT 184 距離 ≤52、落地起 9 幀沒有 C 的候選。需要分岔驗證|

## 判讀方式

神樂和雙 AI 顯示與大門舊面板相同的血差估計。公式為 `sigmoid(0.030434103856675585 × (己方 HP − 對手 HP))`。兩人的估計相加為 100%。畫面上 PPO 的選招機率、過往勝場占比和本局勝率分開讀。這個值看不到氣量、位置和後續可接傷害，尚未用神樂的資料獨立校準。真人京對八神沿用既有逐幀紀錄的機率。

每局重設，往前找 180 幀內最近的最高點，下降至少 10 個百分點就列入。重疊區間只保留最大的跌幅。勝負結算顯示 100%、0% 或 50%，不拿這次跳動計算驟降。雙 AI 影片用 results.json 的 video_first 還原局間空白，讀取原片的影格顯示時間，避免用固定幀率造成偏移。只有逐幀紀錄時保留局內幀，時間碼留白。

重算舊檔時另給新的輸出目錄。範例把門檻改成 12 個百分點。

```powershell
& "$HOME/anaconda3/envs/KofAI/python.exe" -X utf8 -B training/winrate_review/fight_review.py experiments/iori_daimon_neutral_v5/show10 --out training/winrate_review/reports/duel-12pp --threshold 12
```

## 驗證

神樂 headless 重播共 35,915 幀，frames.csv、decisions.jsonl 和 results.json 與舊檔逐位元一致。雙 AI 的面板從首局回放到第三局 F1454，共 8,015 幀。全十局對戰紀錄共 29,416 實戰幀，包含雙方視角合計 58,832 筆。分岔驗證另見 [八神說明](R03/summary.md)。

[神樂面板](preview/chizuru.png) · [八神 F1306](preview/duel-1306.png) · [八神 F1454](preview/duel-1454.png)
