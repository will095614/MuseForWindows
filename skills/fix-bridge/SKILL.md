# Fix Bridge — 檢查＋修復 Windows 連線

## 什麼時候用這個 skill

使用者的 Windows 連線出問題時用，例如「修一下我的 Windows 連線」、「Tray 怎麼是黃的」、「Jupyter 連不上」。裝新電腦也走這個 skill 裡面的安裝分支，不另開 skill。

## 輸入

- 連線異常現象或問題描述（例如 Tray 圖示顏色、無法登入 Jupyter）；若遠端通道已斷，需由使用者配合提供本機狀態。
- 若走安裝分支：目標電腦環境狀態。

## 一個流程：檢查 → 修復 → 再驗收

### 1. 檢查（照順序測，定位斷在哪一段）

依序測這四段，先找到斷點再修，不要亂修：
1. Tailscale 通了沒（不要直接 curl／ping tailnet IP，那會回傳假失敗訊號；改用 driver 登入測）
2. Jupyter 登入成功沒
3. Tray 狀態（遠端檢查 Tray 程序／心跳與 log，或請使用者回報系統匣圖示綠／黃／紅／灰）
4. kernel 數量
- 若第 1 或第 2 段已不通（遠端通道中斷），後續 Tray 檢查與修復需引導使用者在 PC 本機操作（例如查看系統匣圖示顏色、重啟 Tray 或手動執行桌面備援 bat）。
- 隧道本來好好的、幾個月後突然斷了，先懷疑金鑰過期：到 Tailscale 管理後台看兩台裝置（Windows 電腦＋Muse 虛擬機）的金鑰是否過期（預設 180 天，見 `docs/tailscale.md`），過期就改成永久再重連。

### 2. 修復（只修斷掉的那一段）

- Tray 重啟
- 排程／看門狗修復：重跑 `docs/install-steps.md` 第 6 步該排程的那一組指令（看門狗重跑 `Set-ScheduledTask` 那一句），再用 `Get-ScheduledTask` 查設定（`DisallowStartIfOnBatteries=False`、`StopIfGoingOnBatteries=False`、`ExecutionTimeLimit=PT0S`）；設定跑掉會讓筆電用電池時不啟動、72 小時後被砍
- `MuseBridgeTray.settings.json` 不見了或 `UserProfile` 不對（登入前啟動後 Jupyter 密碼登不進）：重跑第 5 步寫設定檔那一句，用安裝當下的 `$env:USERPROFILE` 重寫，不要手打 JSON
- 清 `user_stopped.flag`
- 暫停看門狗：用 `watchdog_pause_until.txt`（ISO-8601 UTC、上限 15 分鐘自動失效），**不要用 `Disable-ScheduledTask`**，那會自斷遠端通道
- 清閒置 kernel：留最近幾個；清 kernel 會殺掉整個 detached process tree，長任務要改走 WMI（見 `run-muse-local`）
- 會中斷連線的操作（例如重啟 Jupyter／Tray）不要直接由 kernel 驅動，應經 WMI 獨立腳本搭配 try/finally 收尾，或引導使用者在本機執行（見 `run-muse-local`）

### 3. 再驗收

- 修完**再測一次**檢查流程。
- 通過了才說修好了；沒通過就報出來是哪一段還壞著，不要硬說修好了。

## Tray 語意（修的時候不要搞錯）

- 圖示：綠＝正常、黃＝啟動中或 Tailscale 未連、紅＝啟動失敗／port 8888 被佔用／無法取得 Tailscale 位址／24 小時自動重啟失敗達上限、灰＝已停止（按「停止 Jupyter」時；按「結束」則圖示會消失）。
- Tray「結束」只停 Jupyter，不停 Tailscale。
- `user_stopped.flag` 存在時，看門狗不會把 Jupyter 拉回來；重開機後開機／登入排程（`MuseBridge-Boot` 與 `MuseBridge-Login`）啟動時都會清掉這個旗標。
- 看門狗每分鐘檢查，心跳連續兩次未變才重啟 Tray；Jupyter 崩潰約 7 秒自動重啟；log 超過 1MB 會輪替。

## 安裝分支：裝新電腦

使用者說「在另一台電腦上裝一套／重裝 Tray」時走這裡。安裝就是照 `docs/install-steps.md` 一步步做；每台電腦的密碼與 Tailscale IP 各自獨立，電腦之間不共用。

0. **先確認到電腦端且檔案就位**：開始前先問使用者「你現在是在 Windows 電腦前面嗎？」——手機只能看說明、不能安裝，不在電腦前就停下來等他到電腦前再開始；同時確認 repo 檔案已放在電腦上（預設 `C:\MuseForWindows`，若使用者解壓到別的路徑就用那個路徑；見 README 第 0 步）。
1. 照 `docs/install-steps.md` 依序做第 1 步到第 10 步：先確認 Antigravity CLI（`agy`）已裝好（`agy --version` 有反應；沒裝就先照前置條件裝好，否則第 10 步驗收一定失敗）→ 裝 Python → 裝 Tailscale 並把兩台裝置（Windows 電腦＋Muse 虛擬機）Tailscale 金鑰設為永久（若缺少 Python 或 Tailscale，先停下來引導使用者手動安裝，裝完再繼續）→ 建 venv（`C:\jupyter-env`）＋裝 JupyterLab → 設 Jupyter 密碼 → 編譯 Tray 並放到 `C:\MuseBridge`、寫入 `MuseBridgeTray.settings.json`（安裝當下的個人目錄寫死，必做）→ 建三個排程（`MuseBridge-Login` 登入後 30 秒／`MuseBridge-Boot` S4U 登入前 headless／`MuseBridge-Watchdog` 每分鐘看門狗，三個都加 `-Settings`）→ 建三條系統防火牆規則（`MuseBridge-Allow-Tailnet`／`MuseBridge-Block-LAN`／`MuseBridge-Block-Public`）→ 建桌面 bat（只作手動備援，不放 Startup）→ 填 `jupyter/config.json` → 跑 `scripts/check-all` 驗收。第 6、7 步必須用系統管理員權限（第 3、5 步寫入 `C:\` 根目錄亦建議用系統管理員權限）。
2. 該電腦的本地 Jupyter 密碼走文字檔交接（檔名 `jupyter-password.txt`、用附件上傳給 Muse，絕對不要貼在對話文字裡；Muse 存在自己工作區並把路徑寫進 `jupyter/config.json` 的 `password_file` 欄位），交由該電腦的 Muse 使用。
3. 已裝舊版的人升級時，先刪舊的 Startup 捷徑（開機跑黑窗 bat）再建排程（照 `docs/install-steps.md` 第 6 步）。

修復時只重做壞掉的那一步，並說清楚是第幾步，不要從頭重跑全部。

## 驗收

- 修復後檢查流程全部通過，或失敗時明確報出還壞的那一段。
- 安裝後 Tray 變綠、Jupyter 登得進，並通過重開機驗證：冷開機登入前可 headless 啟動、登入後 Tray 接手變綠、手動按結束後看門狗不拉回、重開機後自動回來。
