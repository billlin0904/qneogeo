# 大門 v1.9　逆向換防

[完整結果](summary.md) · [全角色排行](results/ranking.csv) · [換防時機](results/timing_by_character.csv) · [實戰介入](results/contacts.csv)

在這個目錄執行 `./start.ps1` 可開啟大門 v1.9 的 AES 單人實戰入口，延用既有聲音、面板與連續錄影。批次評測只用無頭模擬器。v1.8 和原有啟動入口均保留。程式需本機 KofAI 環境、KOF98-Vision-Lab、FBNeo 與合法遊戲、BIOS、既有開局存檔以及 v1.7、v1.8 的程式與權重。路徑見 run.ps1 及 ../v17/results/imports-new.json。

## 接線與範圍

`live19.Live` 在 v1.8 的決策後檢查當前按鍵、動作與鎖定旗標，只有可動且符合條件的方向請求能改按。對手跳攻、近身、三幀內接近且估計四幀內可能交錯時，使用 `timing19.pt` 選擇保留原方向判定、立即或再等 1–4 幀換防。換防在訊號起算第 0–7 幀有效，落地、換招、被打中或有新承諾動作時釋放。啟動後事件格式為 `cross19:ACT:選項:經過幀:原方向:相對X:相對Y:原按鍵:新按鍵`，選項 1 代表立即，2–5 代表等 1–4 幀。每次只記第一次改按。無法從事件數推算挨打減少數。

訓練以一次決策到首次接觸為一個樣本。每個可介入的存檔實跑六種防禦。PPO 依目前策略抽樣，以對應分岔的回饋更新。純方向測試預設提出站防。stack19 和 mirror19 在站防請求上接入兩層正式防守，另外用 bench19 驗證有攻守選擇的完整控制器。測試只涵蓋 cue19.AIR 列出的動作與指定腳本。side 0 代表大門 P1，1 代表 P2。訓練沒有用座位、角色名稱或對手按鍵。

## 重建

請使用同層級的獨立副本，建立空的 logs、results、runs，避免重用已完成檔。依序執行以下命令。依本機負載可降低批次工作數。正式回歸前固定模型、程式及依賴，results/frozen.txt 是本輪 SHA-256 清單。

```powershell
& ./run.ps1 pool19.py trainset 15
& ./run.ps1 pool19.py extra 15
& ./run.ps1 train19.py
& ./run.ps1 test19.py
& ./run.ps1 smoke19.py
& ./run.ps1 regress19.py
& ./run.ps1 pool19.py choi 1
& ./run.ps1 pool19.py holdout 15
& ./run.ps1 check19.py check 0 1
& ./run.ps1 stack19.py holdout 0 1
& ./run.ps1 pool_mirror19.py
& ./run.ps1 timings19.py timings 0 1
& ./run.ps1 validation19.py
& ./run.ps1 pool19.py bench 16
& ./run.ps1 audit19.py
& ./run.ps1 contact19.py replay
& ./run.ps1 report19.py
```

每個正式開局的 JSON 與 CSV.GZ 保留在 runs，未勝另留開局 .state。模型更新後應另開版本目錄與雜湊清單。前版的原始 5,100 局也需保留供逐幀核對。
