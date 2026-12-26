# 大門 v2.1

[完整報告](summary.md) · [三版圖表](results/comparison.png) · [51 種形態明細](results/ranking.csv) · [真人分岔](results/human_comparison.csv)

本目錄接在 v2.0 的 Live 類別上。實戰規則在 [live21.py](live21.py)，距離門檻由 MIN_GAP 控制。通用防守沿用 v2.0 的 game20.json、ppo20.pt 與時序表。舊版與八神不需替換檔案。

## 本機執行

進入本目錄後用 PowerShell 操作。run.ps1 會切到既有 FBNeo 工作目錄，載入 KofAI 和相依版本。報表和檔案校驗使用系統 Python，統計另需 SciPy。兩個實戰入口擇一使用。

```powershell
# 你用京打大門，預設十局
./run.ps1 human21.py --rounds 10
# Level 8 家用單人模式
./start.ps1
```

## 只讀核對

```powershell
python -B freeze21.py
python -B verify21.py --check
```

## 實驗步驟

以下是本次重現流程，會重新輸出本版分析檔。若要從空白重新跑，請在平行的新目錄複製程式與規格，保留同層 v1.9、v2.0 及更早相依目錄。不要刪除 runs 清空進度。配對引擎跳過已完成的 JSON，封存後勿混用其他控制器。

```powershell
New-Item -ItemType Directory -Force -Path results,human,logs,runs,smoke
./run.ps1 human_test21.py full
./run.ps1 shadow21.py
python -B humanstats21.py
python -B human_compare21.py
./run.ps1 pool21.py smoke 4
./run.ps1 test21.py
./run.ps1 human21.py --test
# 僅新目錄第一次寫入凍結清單
python -B freeze21.py --freeze
./run.ps1 pool21.py bench 16
python -B audit21.py
./run.ps1 details21.py
python -B analysis21.py
./run.ps1 graph21.py
python -B report21.py
python -B verify21.py
```

本次 audit21.py 與 details21.py 使用 --watch 同步等候已寫完的局，完成後也能依照上面順序離線重建。凍結清單記錄當地版本目錄名，從不同名稱的空目錄重跑須建立該目錄自己的清單。

## 逐幀檔與統計口徑

- runs/0000.json 至 5099.json 各自對應同名 .csv.gz，未勝局另附開局 .state。無須連網。
- human/replay.csv 核對真人原局。human/branches.csv.gz 保存 242 個分岔。human/continuous_trace.csv.gz 保存從每局開頭接手的資料。兩種重播用途不同。
- results/games.csv 的 v19、v20 為基準結果，outcome 是 v2.1。side 0／1 代表大門 P1／P2。v19_first、v20_first 是相對各基準第一次改變按鍵的幀號，0 代表沒有按鍵差異。
- results/ranking.csv 中 v19_delta 和 v20_delta 都是 v2.1 勝場減去欄名指定版本勝場。每種形態共 100 局，差值也等於勝率差的百分點。
- results/arbitration.csv 的 gap 取送鍵前一幀，priority 為專屬防守接手，skip 為選招階段跳過天地返，brake 為送拳前攔截。實戰沿用 v2.0 日誌欄名。
- results/decisions.csv 為選擇與分布，results/observations.csv 為有效觀測，results/execution.csv 為送鍵與實際出招。entered 表示從送鍵算起第幾幀確認動作，0 表示未確認。
- results/first_points.csv 和 first_by_form.csv 只比首次不同按鍵，無法隔離後續策略的影響。
