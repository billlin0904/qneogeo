# 神樂千鶴 v0.1

新建的 CNN＋PPO 選招模型、指令執行器、連段驗證與單人模式錄影工具。用本機已有的 FBNeo 環境與家用版選角存檔，沒有引用其他角色的權重。訓練與影片輸出集中在各自的 `runs/<版本>/`。所有寫入工具拒絕覆蓋已有的輸出目錄。

- [連段候選](連段彙整.md)和 [CSV](combos.csv) 先匯入。[options.py](options.py) 實作逐幀指令與命中確認，[verify.py](verify.py) 逐招比對 HP、ACT、連擊與耗氣。
- [batch.py](batch.py) 用 38 名一般角色、兩個座位、首擊後蹲防與全防各測一次。每個角色四項皆過才開放那一套。[policy.py](policy.py) 讀取驗證表，核對程式與資料指紋，搭配距離、氣量與牆角條件篩選。未測的特殊版角色只允許基本動作。
- [train.py](train.py) 從隨機初始化訓練選招。網路看最近 16 幀各 26 個特徵，兩層一維卷積、96 維共享層與策略、價值雙頭。每步選一個動作，由執行器逐幀照命中訊號決定是否追打。獎勵為己方淨損益除以 33，回合勝加一、敗減一。沒有因為使用大絕就額外加分。
- [challenge.py](challenge.py) 用按鍵操作家用版選單與神樂，2P 由原生 CPU 操控。決策以當下合法分布抽樣。[挑戰規格](run_plan.md) 記錄了停止條件。
- [proof.py](proof.py) 另錄大絕練習片，預設一顆氣，操作由固定測試腳本產生。這項測試只看各套指令能否成立。

## 本機執行

使用 Windows KofAI 環境。需要合法 KOF ’98 ROM、BIOS、FBNeo 核心、AES runtime、選角開局池、KOF98-Vision-Lab 的 fbneo_client、FFmpeg、PyTorch、Pillow 及 OpenCV。可用 `KOF98_LAB`、`KOF98_AES_DLL`、`KOF98_RUNTIME_MANIFEST`、`KOF98_AES_POOL` 指定路徑。請從此目錄執行。以下使用新的輸出路徑。

```powershell
$py = "$HOME/anaconda3/envs/KofAI/python.exe"
& $py -B batch.py runs/new/check
& $py -B train.py runs/new/model 64
& $py -B proof.py runs/new
& $py -B challenge.py runs/new
```

程式只測目前實驗的特定站位，換距離與不同時機仍可能落空。訓練階段的對局會更新模型且重用開局，不能拿來當獨立驗收勝率。
