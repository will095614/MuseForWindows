# 架構（architecture）

本文件是 MuseForWindows 的全圖：三池額度、一條通道（本地 Jupyter）、Tray 與看門狗。

## 前置條件／輸入

- 已讀過 README.md，知道本專案只做本地 Jupyter 這條線。
- 知道三個額度池的存在：Muse（Muse 訂閱）、agy Pro 池、網頁版 Gemini 額度。
- 知道自己的佔位符值：`<tailscale-ip>`、`<GitHub 帳號>`、`<工作區路徑>`，填在本機設定檔，不進 repo。

## 步驟／規則／輸出

### 整體架構

```
Muse（雲端，分工＋驗證＋回報）
  │
  ├── Tailscale 加密通道 ──► Windows 電腦
  │                           ├─ MuseBridgeTray（Tray，看門狗、心跳、圖示、log 輪替）
  │                           ├─ JupyterLab（本機執行環境，port 8888；8889 不是自動備援，只是手動改 Tray Port 設定時的備用埠，改了要同步改防火牆）
  │                           ├─ Tailscale（只用來連到本機電腦的 Jupyter）
  │                           └─ agy -p（經本機 WMI 派工，難的 coding 才用，燒 agy Pro 池）
  │
  └── 雲端瀏覽器 ──────────► 網頁版 Gemini（簡單的／看圖，燒網頁版額度）
```

### 三池額度

三個池各燒各的，互不混用：

- **Muse 池**：Muse 自己做分工、驗證、回報，以及本機工作（經 local Jupyter 直接執行），不燒另外兩池。
- **agy Pro 池**：只做難的 coding（大重構、複雜邏輯、批次任務），Muse 自己直接做不了的才派。
- **網頁版 Gemini 池**：只做簡單的、不依賴本機的任務，以及看圖的任務。

什麼任務走哪一池、派工前要確認什麼，見 [quota-routing.md](quota-routing.md)。

### 一條通道：本地 Jupyter

- PC 上的 JupyterLab 是唯一的本機執行通道，根目錄整顆 C 槽。
- 本機工作預設由 Muse 自己經 Jupyter 直接做；agy 只是難 coding 的升級管道，不是預設。
- 連線走 Tailscale，位址是 `<tailscale-ip>:8888`。8889 不是自動備援：Tray 只綁定單一埠（`--ServerApp.port_retries=0`），防火牆也只開 8888；8889 只是手動改 Tray `Port` 設定時的備用埠，改了要同步改防火牆。
- 登入流程寫在 `jupyter/driver.py`（去機密版，讀本機設定檔，不寫死 IP 或密碼）。
- Jupyter 密碼每次讀本機檔案，不另存；密碼走文字檔交接，不貼對話。

### MuseBridge 與 Tray（二合一）

- **MuseBridge 是產品名，Tray 是它的執行期元件**，不再是兩個專案。
- `MuseBridgeTray.exe` 是執行期本體：圖示綠／黃／紅／灰、等 Tailscale、崩潰自動重啟（約 7 秒）、看門狗每分鐘、心跳連續兩次未變才重啟、log 超過 1MB 輪替。
- 安裝照 `docs/install-steps.md` 一步步做：第 1 步裝 Python、第 2 步裝 Tailscale（含金鑰永久）、第 3 步建 venv＋裝 JupyterLab、第 4 步設密碼、第 5 步編譯 Tray 並寫入 `MuseBridgeTray.settings.json`（寫死安裝當下的個人目錄，必做）、第 6 步建三個排程（皆加 `-Settings`）、第 7 步建三條防火牆規則、第 8 步建桌面 bat、第 9 步填 `config.json`、第 10 步跑 `check-all` 驗收。
- 舊 MuseBridge 的 Startup 捷徑（黑窗 bat 自啟）已廢除，改由 Tray headless 自啟，桌面 bat 只留作手動備援。

### 安裝：一條路

安裝只有一種方式，不分對象、不分版本：每個人在自己的 Windows 電腦上，都是以該電腦系統管理員的身分，照 `docs/install-steps.md` 一步步做。

- 管理員 kernel，venv 在 `C:\jupyter-env`。
- 三個排程：登入後 30 秒、S4U 登入前 headless、每分鐘看門狗（皆為最高權限並加 `-Settings`：用電池可啟動、拔掉插頭不停、無 72 小時上限）。
- 三條系統防火牆規則：`MuseBridge-Allow-Tailnet`、`MuseBridge-Block-LAN`、`MuseBridge-Block-Public`。

在另一台電腦上裝一套時也一樣：同一份 `docs/install-steps.md`、同一套步驟；每台電腦的密碼與 Tailscale IP 各自獨立，電腦之間不共用。

### 排程

- `MuseBridge-Login`：登入後 30 秒啟動 Tray。
- `MuseBridge-Boot`：S4U 登入前 headless 啟動。
- `MuseBridge-Watchdog`：每分鐘執行看門狗。
- 三個排程皆加 `-Settings`（`AllowStartIfOnBatteries`、`DontStopIfGoingOnBatteries`、`ExecutionTimeLimit ([TimeSpan]::Zero)`）：用電池可啟動、拔掉插頭不停、沒有 72 小時上限（看門狗以 `schtasks.exe` 建立後用 `Set-ScheduledTask` 補同一組設定）。

### 看門狗與狀態檔

- 看門狗每分鐘檢查心跳，心跳連續兩次未變才重啟。
- 維護暫停用 `watchdog_pause_until.txt`（ISO-8601 UTC，上限 15 分鐘自動失效）。
- Tray 按「結束」只停 Jupyter、不停 Tailscale；`user_stopped.flag` 會擋看門狗拉回，重開機後開機／登入排程（`MuseBridge-Boot` 與 `MuseBridge-Login`）啟動時會清除旗標。
- 詳細行為見 [tray.md](tray.md)。

## 自我檢查／驗收

- 能畫出（或說出）整條鏈：Muse → Tailscale → Tray → Jupyter，以及兩條派工分支（agy、網頁版 Gemini）。
- 能說出三池各自燒什麼、互不混用的規則。
- 能說出安裝是一條路：管理員 kernel、venv 在 `C:\jupyter-env`、三個排程、三條防火牆規則。
- 驗收路徑：冷開機（停在登入畫面時 headless 起 Jupyter → 登入後 Tray 接手變綠 → 手動按結束 → 看門狗不拉回 → 重開機後自動回來）。
