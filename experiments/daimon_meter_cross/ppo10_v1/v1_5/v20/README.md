# 大門 v2.0 實驗入口

[實驗報告](summary.md) · [全角色排行](results/ranking.csv) · [真人京重播分岔](results/human_points.csv) · [收益矩陣](results/payoffs.csv) · [納許解](results/equilibria.csv)

## 在這台 Windows 機器上使用

保留 v1.9。這個目錄的啟動器才載入 v2.0，沒有修改全域設定。請在本目錄執行。

|用途|PowerShell|
|---|---|
|真人 P1 京對新版大門 P2，10 局| `./run.ps1 human20.py --rounds 10` |
|AES 單人通關入口| `./start.ps1` |
|真人入口無畫面自檢| `./run.ps1 human20.py --test` |
|模型、依賴與矩陣測試| `./run.ps1 test20.py` |
|核對凍結檔案| `python -B freeze20.py` |

遊戲和 PyTorch 使用 KofAI 環境。SciPy 線性規劃與統計使用系統 Python。需要本機原有 FBNeo、合法遊戲與 BIOS、KOF98-Vision-Lab、既有訓練權重、v1.7 至 v1.9 程式、開局存檔及相關路徑。可查閱 run.ps1 和 ../v17/results/imports-new.json。

## 實驗流程

以下為這次產出的流程。若要重新訓練，請在相同層級使用全新目錄，複製程式與 plan.md，保留既有模型與結果。批次程式會略過已完成的子檔，不能將兩個版本混在同一個 runs 目錄中。不要在現有目錄重寫訓練成果。

1. `./run.ps1 pool20.py train 16` 和 `./run.ps1 pool20.py check 14` 分別採集訓練和未參訓開局。初版 grid 是驗證腳本方向的試跑，早期有因持鍵過短而變站 B 的案例，已排除。正式表記錄實際 ACT。正式採集時有一個工作程序載入核心失敗，已重跑缺少的分片並驗齊 51 檔。
2. `python -B solve20.py` 解矩陣，再用 `./run.ps1 train20.py` 訓練防守 PPO。用 `./run.ps1 test20.py`、`./run.ps1 check20.py` 與真人入口自檢確認。
3. `./run.ps1 human_test20.py full` 逐幀重現舊版並分岔。單獨 `./run.ps1 shadow20.py` 測連續輸入，再以 `python -B humanstats20.py` 核對京的按鍵與產生事件表。pilot40a 是修正過度攔截前的開發版，不併入正式資料。
4. 只在新實驗目錄執行 `python -B freeze20.py --write` 建立版本指紋，再用 `./run.ps1 pool20.py bench 16` 跑 5,100 局。runs 內每局保留 JSON、CSV.GZ 和非勝局起始狀態。對照組來自 ../v19/runs。
5. `python -B audit20.py` 核對雙版逐幀檔案與配對。`./run.ps1 details20.py` 重新計算每次後驗與抽樣確認送鍵。這兩支也可以在評測期間加 `--watch` 等候資料。
6. `python -B analysis20.py`、`python -B opportunity20.py`、`python -B report20.py`、`./run.ps1 graph20.py` 輸出統計、首次分歧與圖文報告。

## 讀表注意事項

- `results/human_points.csv` 的 point 是原局事件幀，start 是分岔首次可改按鍵的幀。new_grab、new_miss 是窗口內從 1 起算的幀位置，0 表示未出現。send_ab、act51、cross_after_ab、punish 為局內絕對幀。
- `results/decisions.csv` 的 prior 是維持同一局面與亂數、清空此防守層歷史時的抽樣。before_ppo 保留貝氏更新但不混入新 PPO。兩者都只比較當下選擇。
- `results/execution.csv` 的 entered、miss、crossed 以送鍵幀為 1。0 代表未確認。contact 和 damage 為反抓確認旗標。只要沒進入遊戲動作碼，就不能以輸入按鍵推論成功。
- `results/first_points.csv` 只收錄雙版第一次實際按鍵分歧。opportunities 的 brake_close、brake_medium、brake_far 為 brake 子集，不得重複加總。
