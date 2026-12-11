# Run Muse Local — Muse 本地工作手冊

## 什麼時候用這個 skill

Muse 要在使用者自己的 Windows 電腦上工作時用，例如「在電腦上跑這段」、「幫我看一下電腦上的檔案」。這份 skill 是本地工作的操作手冊：怎麼連、怎麼跑、怎麼收尾。**本機工作預設走這個 skill 直接做；只有 Muse 自己直接做不了的難 coding，才走 `call-agy`。**

## 輸入

- 要在本機 Windows 電腦執行的指令、腳本或需讀寫的檔案路徑。
- 連線設定檔（含 `<tailscale-ip>` 與連接埠）與本機密碼檔路徑（不含明文密碼）。
- Muse 這邊的執行環境要先裝 `websocket-client`（`pip install websocket-client`），否則 `JupyterKernel()` 會報 `ModuleNotFoundError`（見 `docs/jupyter.md`）。

## 怎麼連

- PC 上的 JupyterLab 經 Tailscale 連線，`<tailscale-ip>:8888`（8889 只是手動備用埠，不是自動備援），根目錄是整顆 `C:\`。
- 用 `driver.py` 登入；密碼每次讀本機檔案，不另存。
- 直接 `curl`／`ping` tailnet IP 一律失敗，那是假訊號，證明不了什麼；**唯一的連通測試是用 `driver.py` 登入**，登入成功就是通了。補充說明「執行環境的 proxy」是什麼意思：`driver.py` 會讀執行環境的 `HTTPS_PROXY` 環境變數；只有當 proxy 主機名稱是已知的執行環境 egress proxy（`hatch-egress-proxy`）時，才會把連接埠改成 `3130`，其他自訂 proxy 一律原樣使用；沒有設 `HTTPS_PROXY` 時連線就直接走，不經 proxy。proxy 只是 driver 內部的連線方式，不是另一種測試。

## 怎麼跑：看任務長短決定

- **短任務**（快速完成、不需跨 kernel 存活）：直接在 kernel 裡跑。
- **長任務**（耗時較長或需在背景持續執行）：走 WMI `Win32_Process Create` 啟動（起 PowerShell 時加上 `-WindowStyle Hidden` 避免視窗遭誤關中斷），寫狀態檔（PID／開始／結束），跑完讀狀態檔驗收。不要讓長任務掛在 kernel 裡。用 repo 內建的 `jupyter/wmi-run.ps1`（它就是 WMI＋狀態檔的通用工具，狀態檔預設 `wmi-task-status.json`，含 PID／開始／結束／exit_code）。

## Kernel 紀律（最重要）

- 每個 `JupyterKernel()` 都會新建一個 kernel，而且不會自動刪；累積太多會讓 kernel 建立開始回 HTTP 500。
- 定期清閒置 kernel，留最近幾個。
- **清 kernel 會殺掉整個 detached process tree**：長任務一定要走 WMI，不要掛在 kernel 裡再清掉。
- 跑完任務順手看 kernel 數量，太多就提醒清理。

## 讀寫本機檔案

- 可以讀寫電腦上的檔案、讀狀態檔、拉回 log 與結果。
- 機密（密碼檔、token）只讀來登入，不複製、不貼到對話裡、不寫進 repo。

## 破壞性操作不要用 kernel 驅動

- 殺 Jupyter、停 Tray、停看門狗這類會斷遠端通道的操作，**不要用 kernel 驅動**：通道一斷就沒辦法遠端恢復。
- 這類測試要在 PC 端用 WMI 起的獨立腳本跑，腳本自己帶 try/finally 收尾（恢復 Tray、恢復檔案、重開看門狗），並寫驗收檔，Muse 之後再去讀驗收檔（若遠端連線未恢復，改走 `fix-bridge` 或請使用者於本機確認）。
- 看門狗要暫停時，用 `watchdog_pause_until.txt`（ISO-8601 UTC、上限 15 分鐘自動失效），不要用 `Disable-ScheduledTask`。

## 任務做到一半隧道斷了怎麼辦

如果正在本機跑任務時 Tailscale 隧道斷了（電腦睡著、網路斷線、Tailscale 自己掉線），不要急著重跑任務，照這個順序處理：

1. **等一等**：先等 Tailscale 恢復 Connected（筆電喚醒後、網路回來後，Tailscale 通常會自己重連）。
2. **重新檢查**：用 `driver.py` 登入確認通道回來了。
3. **先讀狀態檔，再決定要不要重跑**：如果當時有長任務在跑，先讀它的狀態檔（WMI 長任務寫的狀態檔，含 PID／開始／結束），看任務是還在跑、已經跑完，還是真的不見了。
4. **只有任務真的不見了才重新派**：狀態檔顯示任務還在跑或已完成，就不要重派（重派會重複執行）；只有狀態檔讀不到、或明確顯示任務已消失，才重新派工。

## 驗收

- 任務結果回報了、kernel 數量也看了（太多就提醒清理），才算做完。
- 長任務要有狀態檔（PID／開始／結束）當證據，不要只說「跑完了」。
