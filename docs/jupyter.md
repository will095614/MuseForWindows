# 本地 Jupyter（jupyter）

本文件說明本地 Jupyter 的使用方式：driver／kernel、連接埠、kernel 清理、WMI 長任務。

## 前置條件／輸入

- Windows 電腦已安裝 Python、Tailscale、JupyterLab（照 `docs/install-steps.md` 第 1–3 步安裝）。
- 本機設定檔（`jupyter/config.json`）已填好 `<tailscale-ip>` 與密碼檔路徑 `password_file`（只寫路徑不寫密碼本身，密碼每次讀本機檔案，不另存）。
- Muse 這邊跑 `kernel.py` 需要 `websocket-client` 套件：`pip install websocket-client`（裝在 Muse 自己的執行環境裡，不是裝在 Windows 電腦上；沒裝的話 `JupyterKernel()` 會報 `ModuleNotFoundError`）。
- 安裝是一條路：管理員 kernel，venv 在 `C:\jupyter-env`。

## 步驟／規則／輸出

### 連線

- JupyterLab 位址：`<tailscale-ip>:8888`。8889 不是自動備援：Tray 只綁定單一埠（`--ServerApp.port_retries=0`），防火牆也只開 8888；8889 只是手動改 Tray `Port` 設定時的備用埠（`config.json` 的 `ports` 只是 Muse 這邊的嘗試順序，改了 Tray 埠要同步改防火牆）。
- 連線走 `jupyter/driver.py`（去機密版，讀本機設定檔，不寫死 IP 或密碼）。登入流程（XSRF 加 cookie）寫死在程式裡。
- JupyterLab 根目錄是整顆 C 槽。
- 連不上時，先依 `fix-bridge` 的檢查順序定位：Tailscale → Jupyter → Tray → kernel 數。

### Kernel 使用

- 每個 `JupyterKernel()` 都會新建一個 kernel，而且不會自動刪除。
- 短任務直接跑 kernel；長任務改走 WMI（見下一節），不要讓長任務佔著 kernel。

### Kernel 清理

- kernel 累積太多會導致 HTTP 500，必須定期清理閒置 kernel，保留最近幾個。
- 清理工具：`jupyter/cleanup-kernels.py`。
- **清理 kernel 會殺掉整個 detached process tree**：用 kernel 跑起來的長任務會跟著被殺掉。所以長任務一律走 WMI，不走 kernel。

### WMI 長任務

- 長任務用 WMI `Win32_Process Create` 啟動，與 kernel 脫鉤，清理 kernel 時不會被殺。
- 工具：`jupyter/wmi-run.ps1`，啟動長任務並寫狀態檔（PID／開始／結束）。
- 任務結束後讀狀態檔驗收，不要憑感覺判斷跑完了沒。

### 密碼

- Jupyter 密碼走文字檔交接，不貼在對話裡；每次讀本機檔案，不另存。
- 密碼、IP、帳號等機密一律不進 repo，改用佔位符加本機設定檔。

## 自我檢查／驗收

- driver 能登入 `<tailscale-ip>:8888`（Tray `Port` 改成 8889 時才試 8889，並同步改防火牆），登入後可正常下指令。
- kernel 數量在合理範圍；清理閒置 kernel 後，服務正常，沒有 HTTP 500。
- 長任務走 WMI 加狀態檔，且在清理 kernel 後仍然存活（驗證：kernel 清理不中斷 WMI 長任務）。
- 密碼與 IP 沒有出現在 repo 的任何檔案裡。
