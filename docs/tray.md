# Tray 行為規格（tray）

本文件說明 MuseBridgeTray 的行為規格：圖示狀態、排程、看門狗、暫停檔、結束語意。

## 前置條件／輸入

- Tray（`MuseBridgeTray.exe`）已照 `docs/install-steps.md` 第 5 步編譯安裝到 `C:\MuseBridge\MuseBridgeTray.exe`，並已用 `ConvertTo-Json` 寫入 `C:\MuseBridge\MuseBridgeTray.settings.json`（寫死安裝當下的個人目錄 `UserProfile`，必做，確保 S4U 登入前啟動時 Jupyter 找得到 `.jupyter\jupyter_server_config.json`）。
- 排程與防火牆已建立（見 README「排程與防火牆」一節）。

## 步驟／規則／輸出

### 圖示狀態

Tray 圖示用顏色表示狀態：

| 顏色 | 意思 |
|---|---|
| 綠 | 正常運作 |
| 黃 | 啟動中，或 Tailscale 未連線 |
| 紅 | 啟動失敗、port 8888 被佔用、無法取得 Tailscale 位址，或 24 小時內自動重啟失敗達上限 |
| 灰 | 已停止（按「停止 Jupyter」時圖示變灰；按「結束」時圖示整個消失，並寫入 `user_stopped.flag`） |

### 排程

| 排程 | 觸發 | 備註 |
|---|---|---|
| `MuseBridge-Login` | 登入後 30 秒 | 啟動 Tray |
| `MuseBridge-Boot` | S4U，登入前 headless | 開機時啟動 Jupyter，不等登入 |
| `MuseBridge-Watchdog` | 每分鐘 | 執行看門狗（`--watchdog`），以 `schtasks.exe` 建立後用 `Set-ScheduledTask` 補 `-Settings` |

三個排程皆為最高權限並加上同一組 `-Settings`（`New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)`）：用電池也能啟動、拔掉插頭不停、無 72 小時執行上限。以 `Get-ScheduledTask` 檢查時，三個排程皆須顯示 `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`。

### 看門狗與自動重啟

- 看門狗每分鐘檢查一次心跳。
- 心跳連續兩次未變，才殺掉卡死的 Tray 並透過排程重啟 Tray（Jupyter 本身無回應或崩潰則由 Tray 的健康檢查自動重啟）。
- Jupyter 崩潰時約 7 秒自動重啟。
- log 檔超過 1MB 自動輪替。

### 維護暫停

- 維護時要暫停看門狗，用 `watchdog_pause_until.txt`，內容為 ISO-8601 UTC 時間，上限 15 分鐘，時間到自動失效。
- **不要用停用排程（Disable-ScheduledTask）來暫停**：那會自斷遠端通道，之後無法遠端恢復。

### 需要注意的狀態（紅色圖示）

紅色圖示只表示一件使用者看得到的事：**Tray 認為 Jupyter 出問題，需要你處理**。四種情況會變紅：Jupyter 連續啟動失敗、port 8888 被別的程式佔用、無法取得 Tailscale IPv4 位址（Tray 拒絕退回 `0.0.0.0`），或 24 小時內自動重啟失敗達上限（需手動重啟才清除）。看到紅色圖示時，請照這個順序處理（全部都是你在工作列圖示上按右鍵就能做的事）：

1. 右鍵 →「查看 Tray 紀錄」或「查看 Jupyter 紀錄」，看原因寫的是什麼。
2. 右鍵 →「重新啟動 Jupyter」，等圖示變回綠色。
3. 還是不行就重開機；重開機後 Tray 會自己回來，再看圖示顏色。

不要自己去猜 Tray 內部是用哪個檔案或欄位記錄狀態——圖示顏色和右鍵選單就是全部的介面。

### 結束語意

- Tray 按「結束」：只停 Jupyter，**不停 Tailscale**。
- 按「結束」後圖示整個消失（不是變灰），並寫入 `user_stopped.flag`，看門狗看到這個旗標就不會把 Jupyter 拉回來。按「停止 Jupyter」時圖示只會變灰，不寫旗標，右鍵再按「啟動 Jupyter」就能回來。
- 重開機後，開機排程（`MuseBridge-Boot`）與登入排程（`MuseBridge-Login`）啟動時都會清除旗標，Jupyter 自動回來。

### 驗證流程（冷開機完整路徑）

冷開機 → 停在登入畫面時，登入前 headless 起 Jupyter → 登入後 Tray 接手變綠 → 手動按結束 → 看門狗不拉回 → 重開機後自動回來。

## 自我檢查／驗收

- 圖示顏色與實際狀態一致（正常為綠，啟動中或 Tailscale 未連為黃）。
- `C:\MuseBridge\MuseBridgeTray.settings.json` 存在且 `UserProfile` 為安裝當下的個人目錄。
- 三個排程都存在，觸發與 `-Settings` 設定正確（`DisallowStartIfOnBatteries=False`、`StopIfGoingOnBatteries=False`、`ExecutionTimeLimit=PT0S`）。
- 看門狗每分鐘運作；心跳連續兩次未變才重啟，不是一次就重啟。
- 維護暫停用 `watchdog_pause_until.txt`，且 15 分鐘後自動失效。
- 按結束後看門狗不拉回；重開機後自動回來。
- 上述驗證流程逐項通過：冷開機完整路徑（含登入前 headless）。
