# KOF ’98 三人隊伍的氣量決策

這是可單獨啟用的本機實驗。保留現行版預設。使用 Python 3.10 KofAI 環境、既有角色控制器與本機使用者的 Fightcade FBNeo，僅支援離線 AES。研究輸出根目錄定義在 base.py。初版與修正版的結果和權重各自保存。

## 版本

- 既有版從 fc_team8 讀取已封存的五個開場，等待幀依序為 5、37、32、14、91。
- 首輪用本目錄的程式。發現帶方向 AB 與 MAX 狀態讀取有問題後，保留該版供查核。
- 修正版由 build_refit.py 在輸出根目錄的 revised/src 建立隔離副本，採用無方向 AB 與角色欄位 +0xe1 的 0x10 位元。revised/locked.json 是修正版實際使用的程式和權重雜湊。以該資料夾內的程式為準。

## 決策

sense.py 讀取當前雙方狀態。meter_moves.py 在防禦接觸、遠距離、近身三種情境提供選項。play_meter.Manager 沿用 team.Team 的 adapt.next 介面，保留原本的中立選招與防守。選到 bank 時交還原本控制器，原控制器仍可花氣。大絕的取消必須通過各角色連段命中檢查。

每個角色有自己的 3,560 參數 PPO，輸入含雙方血量、氣珠、量表、MAX、距離、版位、時間、隊友繼承預估、情境、動作意圖與對手後驗。模型以同一起點的離線分岔作為一次決策環境，訓練資料沒有使用實測五趟的結果。子局成績不等於整場勝率。保留原本的角色網路，不會以本批實戰回填訓練集。

## 流程

首次實驗在空白輸出目錄執行。程式以建立新檔方式寫入，已有結果時不應重新執行整批。

1. base.py 封存原檔，collect.py 取樣。probe.py 用訓練副本核對招式。fork_meter.py 生成分岔。
2. 以含 SciPy 的系統 Python 執行 games_meter.py，其他步驟用 KofAI 環境。train_meter.py 分角色訓練並保留種子與留出成績。
3. test_meter.py 和上一層的 unittest 測試通過後執行 run_fc.py。check_runs.py 在各趟結束後以相同按鍵獨立重播比對。
4. investigate_ab.py、investigate_max.py 只用首輪按鍵檔做診斷。verify_input.py 整理原時機的 AB 與爆氣檢查。
5. build_refit.py 後在 revised/src 執行 refit.py，重算 AB，其他招式沿用逐筆相同的結果。重複步驟 2、3，保留兩輪。test_regression.py 核對方向、MAX、資料與雜湊。
6. 兩輪各用 report_meter.py analysis 匯出逐趟、耗氣、換人與均衡資料。根目錄 compare_meter.py 再輸出總比較。confirm_meter.py 的命中窗口是統計用代理量，沒有從每個命中點分岔證實能取消。
7. clear_view.py 只為首輪第 4 趟建立可選擇的觀賞用重播。聲音環境與訓練加速模式有機會出現差異，若發生會在下一個檢查點還原並留下日誌。正式成績以連續輸入及未使用還原的獨立查核為準。

舊回放的續播修復工具為 checkpoints.py、repair_viewer.py 和 resume.py。它們不參與對戰或計分。
