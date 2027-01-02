# 三對三氣量決策 v2

這是 KOF ’98 本機 FBNeo 的獨立實驗，保留舊有 Team 和角色模型。正式對照從 AES 冷開機選 8-EXPERT，使用 TEAM PLAY，P1 順序固定八神、大門、神樂。P2 由遊戲控制。

## 讀取這輪結果

- 程式與訓練輸出分開。輸出在 G:/CodexOutputs/kof98/team_meter_v2。報告在 analysis/report.md。
- 依賴本機原專案、KofAI 環境、原有模擬器與遊戲、team_meter_v1/revised/src 凍結的輸入修正版、原始 test02 與 test02b 紀錄。所有路徑集中在 shared.py 及 v1 的 base.py。執行 long_games.py 用裝有 SciPy 的系統 Python，其他步驟使用 KofAI。
- agent27.pt、agent2.pt、agent15.pt 只是氣量決策的 actor–critic。不可覆寫三個角色的基底權重。manager_v2.Manager 接到原 team.Team 的 adapt 介面，接收當下狀態和先前反應。線上不續打。
- local/long 是完整資源決策。local/guarded 是後續探索版，載入 incumbent/gate.json 選擇哪些角色與情境能採用。local/revised 是在本機重測的短期版。
- 各趟 frames.csv 從開機第 1099 個空白輸入後開始。p1.u16 為小端序 16 位按鍵，含選單指令。replicated.json 代表已用這些按鍵從冷開機逐幀核對。讀取 results.json 可找每個對手的開始和結束幀。
- 在此目錄可執行 python -B evaluate_v2.py base revised long guarded 只讀取已完成的測試。要重建報告，用 python -B report_v2.py 另取一個未使用的子目錄名稱作參數。

## 重新實驗的順序

請先在 shared.py 指定新的 ROOT 空目錄。這些腳本預設新增檔案，已完成的實驗勿原地覆寫。

1. capture.py 重播舊隊伍，擷取第一擊有氣局面並封存對照。engine.py pilot 建立計畫並按角色隔離程序。probe_v2.py 在訓練副本核對招式。batch.py 用 9 個獨立程序分岔，recheck.py 用逐幀按鍵驗證每條路線，audit_carry.py 查結算後變動。所有分岔以相同初始 RAM、控制器重置和亂數種子開始。沒有假設玩家心理記憶也由模擬器存檔保存。
2. long_games.py 只讀訓練折估計矩陣與納許解。train_v2.py 以 PPO 各訓練一個資源策略，記錄驗證折的固定後驗結果。執行 test_v2.py 與上一層的 unittest 測試。
3. local_run.py revised 6 與 local_run.py long 6 分別執行整組本機實戰。verify_runs.py 以儲存的輸入獨立檢查 long。當輪結果完成後才進入比較。
4. 探索門檻使用 incumbent.py 和 validation_gate.py。test_gate.py 通過後執行 local_run.py guarded 6。環境變數 REPLICATE_ARM 設為 guarded 再執行 verify_runs.py。兩個實驗用相同的資源 PPO 與收益矩陣，沒有利用正式對照資料再訓練。
5. report_v2.py 匯出分析。所有訓練、獨立驗證與實戰組都依整個開局隔離。追加門檻是在看到首輪結果後才設計，若要決定部署，應另做新開局確認。

## 解讀限制

- 受測的是第一個資源選擇，接著交回原角色直到換人或過關。遊戲實際決定對手反應。沒有對 P2 寫入指定招式，矩陣四欄以同局面省氣路線的反應分組。某些格子只能從同類資料估算。
- 模型用第一下命中決定接法，最後按鈕另查第二下。統計的「二擊窗口」只能代表潛在取消機會。選擇大絕、實際發動、對手受傷是三件不同的事。
