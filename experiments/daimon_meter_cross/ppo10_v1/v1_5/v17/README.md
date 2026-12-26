# 大門 v1.7　前跳 D 命中確認

這是 qneogeo 的訓練與回歸分支。大門保留 v1.6.1 的克拉克衝抓暗轉反擊，另外在可動中立加入按形態和氣量選擇的前跳 D。原版目錄未改。這次重訓的是獨立的跳 D 戰術 PPO。舊中立 CNN、反制 PPO 與起身策略沿用。

- [實驗報告](summary.md) · [配對規格](preregister.md) · [v1.6.1 基準](../v16_1/summary.md)
- [實戰控制器](omega_live.py) · [選招與觀察](neutral17.py) · [送鍵與停手](link17.py)
- [距離與節奏](profiles.json) · [完整收益及均衡](jump17.json) · [PPO 權重](jump17.pt)
- [控制器測試](test_jump17.py) · [離線檢查](verify17.py)

## 離線核對

在本目錄以 Python 3.10 以上執行 `python -B verify17.py`，只用標準函式庫即可核對每格局部收益、雙方分布與對偶落差。求解需 NumPy 及 SciPy。從數表重訓只需 NumPy 和 PyTorch，執行 `python -B train17.py` 會重建權重和 PPO 曲線，請在副本操作。

## 實機依賴

Windows 實機沿用本機 KofAI、KOF98-Vision-Lab 的 training/daimon 與 FBNeo 函式庫、AES 原始開局池。完整環境與 ROM、BIOS、動態函式庫、遊戲存檔、逐幀壓縮檔均未打包。本分支可直接核對矩陣，重打與實戰仍需要本機環境。路徑配置見 [啟動器](../fight17.ps1)、[畫面入口](arcade.py) 和 [共用控制器](nash_live.py)。[基準依賴](results/imports-base.json) 及 [新版依賴](results/imports-new.json) 記錄本機載入的來源及 SHA-256，標籤 project、lab、session、fbconfig 對應 [inventory17.py](inventory17.py) 的四個根目錄。原始位元雜湊會受 Git 換行設定影響。

既有環境執行 `./start.ps1` 可進入家用單人流程。批次測試全程無畫面、無錄影，沒有改動遊戲 ROM 或 AI 八神。正式比較只換大門決策端，測量腳本中的控制權與氣量設定僅用於建表及受控驗證。

## 重建順序

以下指令在獨立工作副本的 v17 目錄執行。建立 logs、results、runs 後，先備妥相鄰的 pool/0-100.state 到 pool/1-199.state。校準和訓練會覆寫副本內的同名產物，正式對局以每局 JSON 作完成標記，可中斷續跑。重做完整對照時必須從空的 runs 目錄開始，不可混用不同權重的結果。

```powershell
& ../fight17.ps1 batch17.py sweep 5
& ../fight17.ps1 batch17.py spacing 3
python -B profiles17.py
& ../fight17.ps1 batch17.py table 6
python -B solve17.py
& ../fight17.ps1 train17.py
& ../fight17.ps1 batch17.py check 4
& ../fight17.ps1 test_jump17.py
& ../fight17.ps1 batch17.py recheck 6
python -B verify17.py --recheck
& ../fight17.ps1 batch17.py base 16
& ../fight17.ps1 batch17.py new 17
python -B audit17.py base
python -B audit17.py new
python -B attempts17.py
python -B report17.py
```

配對以編號決定角色、座位、開局及種子，工作程序數量不影響正式配對。建表時若更改程序數，請隔離不同批次的 CSV。重播克拉克兩個分岔另用 `& ../fight17.ps1 highlights17.py`，需原錄影對應的 frames.csv 和兩份開局存檔。


