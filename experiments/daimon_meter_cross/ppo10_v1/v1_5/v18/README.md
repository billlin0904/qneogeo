# 大門 v1.8　上中下段與連續防守

[結果摘要](summary.md) · [全角色表](results/defense_table_zh.csv) · [逐形態比較](results/ranking.csv) · [配對規格](plan.md)

## 如何使用

本目錄執行 `./start.ps1` 會進入實戰家用單人模式，載入 v1.8 的防守層，沿用 v1.7 的 Level 8、兩勝制、聲音、右側看板、連續錄影與輸出格式。每次實戰的檔案放在本目錄的 sound-時間戳子資料夾。原本 v17/start.ps1 仍可單獨使用。批次回歸採單回合，不啟動畫面、聲音與錄影。

需要同一台電腦的 KofAI 環境、FBNeo、合法的本機遊戲與 BIOS、KOF98-Vision-Lab、v17 及相鄰 pool 開局存檔。路徑見 [run.ps1](run.ps1) 和 [v1.7 依賴表](../v17/results/imports-new.json)。沒有將 ROM 或完整存檔封裝進程式。

## 防守接線

[play18.py](play18.py) 和 [bench18.py](bench18.py) 都使用 [live18.Live](live18.py)。Live 先執行 v1.7 的選擇，再由防守層檢查可否修正方向。每幀以對手形態、ACT 和已格擋段數查表，換 ACT 就重置。受創、已經送出攻擊鍵或跳躍、已承諾的連段和投技輸入保留原樣。兩種姿勢都可擋時保留舊姿勢。只有在合格時機與距離內、PPO 與已量測的必要防禦姿勢一致時，才會改送後或下後。這層不讀 CPU 按鍵，不做線上分岔。

逐幀事件 `guard18:159:2:7:mid:96:64` 代表 ACT 159 第二段、動作觀測第 7 幀（零起算）的中段修正，原相對方向為下後，改成後。每個段次只記第一次改按。切換左右時以當前相對位置決定方向。替換方向的持續幀數與事件數不同。

[scan18.py](scan18.py) 依同一狀態分岔，讀取 hitstop 新起點、接觸類別和大門防禦 ACT。成功格擋後存下該幀，再測下一段。上段、下段、中段以分岔結果命名。CSV 的 source 紀錄嘗試輸入，遇到指令被遊戲忽略、改招或動作變體，歸類依實際 ACT。相同 ACT 可能包含特殊派生或再次起手，段次代表連續 ACT 內實際觀測到的格擋次序。無法雙向確認、證據衝突或僅單筆證據的欄位都不強制改按。

## 重建與驗證

在獨立副本建立乾淨的 results、runs、logs 子目錄。以下按順序執行。已完成的掃描與正式局有完成標記可續跑，請勿在同一 runs 目錄混入不同權重。訓練只使用三批分岔樣本的 P1 側。P2 留出測試使用純 P1 表，實戰表則用兩側量測彙總。交叉招式驗證與路卡爾重播均不進訓練。重建本輪原始版本時應保留 results/frozen.txt，重新訓練的權重若序列化位元組有變化，請在新目錄為新實驗另存獨立雜湊。

```powershell
& ./run.ps1 pool18.py scan 13
& ./run.ps1 pool18.py extra 5
& ./run.ps1 pool18.py timing 16
& ./run.ps1 build18.py
& ./run.ps1 train18.py
& ./run.ps1 test18.py
& ./run.ps1 smoke18.py
& ./run.ps1 regress18.py
& ./run.ps1 pool18.py check 2
& ./run.ps1 cross18.py
& ./run.ps1 pool18.py bench 17
& ./run.ps1 omega18.py 3
& ./run.ps1 audit18.py
& ./run.ps1 report18.py
```

路卡爾分岔需要本機 v17/logs/overhead 的六個原實況存檔與 fork.csv。正式對照需要原來 v17/runs/new 與 v17/results/games_new.csv。稽核包括兩版終局、逐幀檔 SHA-256、首個按鍵分歧、種子、開局、v1.7 外部依賴以及 [本輪凍結版本](results/frozen.txt)。若在另一台電腦用 Git 取回，換行差異會影響逐位元組雜湊。
