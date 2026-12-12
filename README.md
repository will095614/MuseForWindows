# MuseForWindows

*使用 Muse、Gemini 4 Neon xhigh、Orchestrator Neon 編程整理*

> **請先到你的 Windows 電腦前面再開始；手機只能看說明，不能安裝。**

## 這是什麼（先看這 5 行就好）

1. 這是一套做法：讓你的 Muse 連進你自己 Windows 電腦上的 Jupyter，幫你讀寫檔案、執行程式。
2. 你只需要一台 Windows 電腦，和大約 20–30 分鐘。
3. 你要做的事很簡單：把這個 repo 貼給你的 Muse（在對話裡貼上 GitHub 網址 https://github.com/will095614/MuseForWindows，或把下載的 ZIP 當附件傳給它），照著它帶你走的步驟，在你自己的電腦上點幾下、打幾行指令。
4. Muse 會負責分工、檢查、驗收和回報；裝好之後，它就用這套方法幫你工作。
5. 記住：**手機只能看說明，不能安裝**——所有安裝與設定步驟，都一定要在 Windows 電腦前面做。

本專案只做一條線：**本地 Jupyter**。Muse 在雲端做分工、驗證與回報，透過 Tailscale 連到你自己 Windows 電腦上的 Jupyter，本機工作（寫小程式、跑指令、讀寫檔案）由 Muse 自己直接做；只有難的 coding 才派給 agy，簡單不依賴本機的任務才派網頁版 Gemini。

## 給 Muse：這份 README 是你的入口

**如果你是 Muse，別人把這個 repo 貼給你，代表他要你帶著他從零開始完成一切。請照下面的順序走，不要跳步，不要自己猜他的電腦現況。**

### 第 0 步（先問，再動手）：你現在是在 Windows 電腦前面嗎？

在做任何事之前，先問使用者一句話：

> **「你現在是在 Windows 電腦前面嗎？」**

- 如果他說**不是**（例如正在用手機）：**停下來，不要開始安裝**。告訴他：「請你先到 Windows 電腦前面，手機只能看說明，不能安裝。到了電腦前面再告訴我，我們再開始。」
- 如果他說**是**：繼續往下走。

Muse 無法偵測使用者是用手機還是電腦貼上 repo，所以這一問不能省。

### 你的任務

帶使用者完成：把檔案放到電腦上 → 裝好 MuseBridge → 連通本地 Jupyter → 驗收通過。裝好之後，你就用這套工作流幫他工作。

### 請照這個順序讀，再動手

0. **先確認檔案已經在他 Windows 電腦上**（見下方「第 0 步：把檔案放到電腦上」）。檔案不在他電腦上，就沒辦法安裝。
1. **先讀 [docs/quota-routing.md](docs/quota-routing.md)**，了解三池分工：什麼任務走 Muse、什麼走 agy、什麼走網頁版 Gemini。之後真的要派工時，派工前才問使用者模型（兩個平台派工前都要問模型／檔位，問的時候直接列出選項；使用者當次已直接指定就不用問。網頁版：模型 Hydrogen／Neon＋思考程度低／中／高；agy：檔位就是模型 ID。兩個平台檔位不一樣，不可互抄）。
2. **再讀 [docs/tailscale.md](docs/tailscale.md) 與 [docs/jupyter.md](docs/jupyter.md)**，了解連線是怎麼建立的：Tailscale、Jupyter 登入、連接埠、kernel 紀律。
3. **走 `fix-bridge` 的安裝分支裝 MuseBridge**（不是另外一個 skill，安裝收在 `fix-bridge` 裡面）：照 [docs/install-steps.md](docs/install-steps.md) 的 10 步完整操作流程，一步一步帶他做（每一步都在他自己的電腦上手動執行，Muse 在旁邊帶、幫檢查）。安裝細節見 [docs/tray.md](docs/tray.md) 與 `musebridge/MuseBridge-教學.html`。
4. **裝完用 `scripts/check-all` 驗收**（Tailscale、Jupyter、Tray、kernel 數、agy CLI），全部通過才算裝好。
5. **之後的工作就走 skills**：`call-agy` 派 agy、`run-muse-local` 在本機跑任務、`fix-bridge` 修連線。`call-gemini-web`（派網頁版 Gemini）尚未收進 repo，目前派工規範先見 [docs/call-gemini-web.md](docs/call-gemini-web.md)；`call-agy` 的細節見 [docs/call-agy.md](docs/call-agy.md)。

### 誰做什麼：先分清楚，再開始

你（Muse）還沒連上他的電腦之前，很多事你做不了。以下這張表是底線，請照著分工，不要假裝你能替他點滑鼠、替他打密碼。

| 你（Muse）可以做的事 | 一定要使用者本人在自己電腦上手動做的事 |
|---|---|
| 讀 repo 裡的文件與 skill，照順序帶他走 | 註冊 Tailscale 帳號（先註冊免費帳號，再下載安裝） |
| 一步步教他檢查、安裝、排查，問他每一步的結果 | 在自己電腦上安裝 Python 與 Tailscale（裝好再回報你） |
| 連通之後，經 Jupyter driver 檢查、跑指令、讀 log、清 kernel | 在自己電腦上照 [docs/install-steps.md](docs/install-steps.md) 一步一步執行指令（第 5 步編譯 Tray 時，需先依 `MuseBridgeTray.cs` 註解在本機編出 `MuseBridgeTray.exe`；這些步驟都要在你自己的電腦上手動做，你還沒連上之前，Muse 替你跑不了） |
| 寫 prompt file、派 agy、讀 EXIT 檔驗收、回報證據 | 設定 Jupyter 密碼 |
| 真的需要派 agy 時才問他模型／檔位並直接列出選項（當次已直接指定就不用問；agy 檔位即模型 ID，網頁版問模型＋思考程度），等他選了才派；能自己直接做的事不派工、不用問 | 把 Jupyter 密碼檔交給自己的 Muse（走文字檔交接，不貼在對話裡） |
| 驗收失敗時，報出是哪一段壞了，不要硬說修好了 | 在雲端瀏覽器登入網頁版 Gemini（登入狀態留在雲端瀏覽器） |

**規則：** 凡是上表右邊的事，你只能教、只能等他回報結果，不能跳過，也不能說「我幫你做了」。他回報了，你才往下一步走。他還沒說完、還沒確認完整清單，你就不要派 agy。

## 第 0 步：把檔案放到電腦上

開始之前，檔案要先在他 Windows 電腦上的一個**固定資料夾**裡。請使用者二選一（用他順手的那個）：

**方法 A：下載 ZIP（不用會 git 也能裝）**

1. 在電腦上打開這個 repo 的 GitHub 頁面（https://github.com/will095614/MuseForWindows）。
2. 點綠色的 `<> Code` 按鈕 → `Download ZIP`，把 ZIP 存到桌面。
3. 在 ZIP 上按右鍵 →「解壓縮全部」，解到 `C:\MuseForWindows`（解壓縮時把目標路徑改成這個資料夾）。如果解壓後裡面多出一層 `MuseForWindows-main` 資料夾，把裡面的檔案與子資料夾全部移到 `C:\MuseForWindows` 根目錄。

**方法 B：git clone（會用 git 的人用這個）**

1. 在電腦上打開 PowerShell（見下方的開法）。
2. 貼上這一句（如果你是從別人的 fork 裝，把 `will095614` 換成那個 fork 的帳號）：

```powershell
git clone https://github.com/will095614/MuseForWindows.git C:\MuseForWindows
```

兩種方法完成後，確認 `C:\MuseForWindows\docs\install-steps.md` 這個檔案存在，才往下走。

## 安裝：照 docs/install-steps.md 一步一步做

安裝由 `fix-bridge` 的安裝分支帶著走，唯一入口是 [docs/install-steps.md](docs/install-steps.md)：一份 10 步的完整操作流程，每一步都寫明要在你自己的電腦上手動做的指令、預期結果、壞了怎麼修。**人負責動手打指令，Muse 負責在旁邊帶路、一步一步幫你檢查**；某一步壞了，就修那一步、重做那一步，不用重頭來。

開始之前還要先裝好 Antigravity CLI（`agy`）：第 10 步的驗收會檢查它，沒裝就過不了。做法見 [docs/install-steps.md](docs/install-steps.md) 前置條件（PowerShell 一句指令安裝，再跑 `agy --version` 確認、第一次跑 `agy` 互動登入一次）。

開始之前，先以系統管理員身分打開 PowerShell（在鍵盤上按 `Win + X`，點「Windows PowerShell（系統管理員）」或「終端機（系統管理員）」；如果沒有這個選項，在開始功能表搜尋 PowerShell，按右鍵 →「以系統管理員身分執行」），再切到 repo 資料夾（`cd C:\MuseForWindows`）。

### 安裝步驟（大綱，細節見 docs/install-steps.md）

1. **裝 Python**——檢查有沒有，沒有就手動裝。
2. **裝 Tailscale 並把兩台裝置金鑰設為永久**——檢查有沒有，沒有就手動裝並註冊免費帳號；連上後請你的 Muse 開瀏覽器到 Tailscale 管理後台，把你的 Windows 電腦與 Muse 虛擬機兩台裝置的金鑰過期都關掉（詳見 [docs/tailscale.md](docs/tailscale.md)），否則金鑰預設 180 天過期，到期那天隧道會無聲無息斷掉。
3. **建 venv 並裝 JupyterLab**——venv 在 `C:\jupyter-env`。
4. **設 Jupyter 密碼**——密碼只存在你自己的電腦上（交接方式見下方「密碼交接」）。
5. **編譯 Tray 並寫入設定檔**——依 `musebridge/MuseBridgeTray.cs` 註解，在本機用 `csc.exe` 編出 `MuseBridgeTray.exe`，再把安裝當下的個人目錄寫進 `C:\MuseBridge\MuseBridgeTray.settings.json`（必做，登入前啟動才找得到密碼設定；編譯指令與前置條件見 [docs/install-steps.md](docs/install-steps.md) 第 5 步與 `musebridge/MuseBridge-教學.html`）。Release 不附 exe。
6. **建三個排程**——`MuseBridge-Login`、`MuseBridge-Boot`、`MuseBridge-Watchdog`，三個都加 `-Settings`（用電池也能啟動、拔掉插頭不停、沒有 72 小時上限）。
7. **建三條防火牆規則**——`MuseBridge-Allow-Tailnet`、`MuseBridge-Block-LAN`、`MuseBridge-Block-Public`，鎖定 port 8888 僅對 Tailnet 與本機開放（擋下區網與公開網路）。
8. **建桌面 bat**——只作手動備援，不再放 Startup。
9. **設定連線設定檔（有兩份，不要只填一份）。** `config.json` 有兩份，一份在你的 Windows 電腦上、一份在 Muse 的工作區裡，填的密碼檔路徑不一樣：
   - **電腦上的那份**（`C:\MuseForWindows\jupyter\config.json`，第 10 步 `check-all.ps1` 用它驗收本機登入）：把 `jupyter/config.example.json` 複製改名成 `config.json`，`host` 填你的 Tailscale IP，`password_file` 填**電腦上**的 `jupyter-password.txt` 路徑。沒建這份，第 10 步會直接報 `Config not found`。
   - **Muse 那份**（放在 `driver.py` 旁邊，Muse 用它連進來）：同樣從 `config.example.json` 複製，`host` 一樣填 Tailscale IP，`password_file` 填 **Muse 工作區裡**的 `jupyter-password.txt` 路徑（見下方「密碼交接」一節）。
   - 兩份的 `config.json` 都絕對不要提交進 repo（`.gitignore` 已經擋住它）。
10. **用 `scripts/check-all` 一鍵健檢**（Tailscale、Jupyter、Tray、kernel 數、agy CLI），全部通過才算裝好。

Muse 這邊也需要一個套件才能用 `kernel.py` 連 kernel：`pip install websocket-client`（裝在 Muse 自己的執行環境裡，不是裝在 Windows 電腦上；沒裝的話跑 `kernel.py` 會報 `ModuleNotFoundError`）。

**裝好的樣子：** 第 10 步 check-all 全部通過，右下角出現 MuseBridge 的圓形 Tray 圖示，圖示變成**綠色**，點兩下圖示可以開啟 JupyterLab。圖示還是黃色表示還在等 Tailscale，詳見 `musebridge/MuseBridge-教學.html` 的「日常使用」一節。

### 排程與防火牆（照 docs/install-steps.md 第 6／7 步建立）

- `MuseBridge-Login`：登入後 30 秒啟動 Tray。
- `MuseBridge-Boot`：S4U 登入前 headless 啟動。
- `MuseBridge-Watchdog`：每分鐘執行看門狗。
- 三個排程都要加 `-Settings`（見第 6 步）：用電池也能啟動，拔掉插頭不會停，沒有 72 小時執行上限。
- 防火牆規則（照 docs/install-steps.md 第 7 步建立，共三條，控管 port 8888）：`MuseBridge-Allow-Tailnet`（放行 Tailnet 範圍 `100.64.0.0/10` 與本機 `127.0.0.1`）、`MuseBridge-Block-LAN`（擋私人區網網段）、`MuseBridge-Block-Public`（擋公用網路設定檔）。

### 升級舊版

已裝舊版 MuseBridge 的人升級時，先刪除舊的 Startup 捷徑（開機跑黑窗 bat 的自啟方式已廢除，改由 Tray headless 自啟），再照 docs/install-steps.md 第 6 步建立排程。桌面 bat 只留作手動備援。

## 密碼交接（請照編號走，不要跳步）

Jupyter 密碼**絕對不要直接貼在對話裡**。正確的交接方式只有一種：走文字檔。

1. **密碼是誰設的：** 照 docs/install-steps.md 第 4 步設定 Jupyter 密碼時，使用者自己輸入密碼（輸入時不會顯示字元，要輸入兩次）。這組密碼只存在他自己的電腦上，不會印出來，也不會寫進任何檔案。
2. **使用者另外建一個密碼檔：** 使用者在自己的電腦上新建一個純文字檔，檔名叫 `jupyter-password.txt`，內容**只有那組密碼一行字**，不要多寫別的東西。這個檔是使用者自己建的，Muse 不會替他建。
3. **用附件上傳給 Muse：** 使用者用 Muse 的檔案上傳功能，把 `jupyter-password.txt` 當附件傳給自己的 Muse。**不要把密碼打字貼在對話框裡**，也不要截圖密碼。
4. **Muse 收到後這樣存：** Muse 把這個檔案存在自己的工作區裡（例如與 `jupyter/config.json` 同一層的 `jupyter-password.txt`），並把它的完整路徑寫進 `jupyter/config.json` 的 `password_file` 欄位。`config.json` 只寫路徑，不寫密碼本身。
5. **Muse 之後怎麼用：** Muse 每次連線登入時，都去讀 `password_file` 指定的那個檔案（`jupyter/driver.py` 每次登入都重新讀檔，不另存密碼），**絕對不要把密碼貼回對話裡**，也不要把密碼寫進 repo、log 或任何要提交的檔案。
6. **忘記密碼或要換密碼：** 使用者照 docs/install-steps.md 第 4 步再設一次新密碼（不用重做其他步驟），再照本節第 2–4 點重新建檔、上傳、更新 `config.json` 的路徑（若檔名或路徑沒變，路徑不用改）。
7. **要刪除密碼檔：** 在 Muse 的工作區裡把 `jupyter-password.txt` 刪掉，並把 `jupyter/config.json` 的 `password_file` 欄位清空或改成新的檔案路徑；同時也要在電腦上重設 Jupyter 密碼（見本節第 6 點／install-steps.md 第 4 步），舊密碼才真正失效——只刪檔案不換密碼，舊密碼還是能登入。

## 架構

```
┌──────────────┐      Tailscale      ┌─────────────────────────────┐
│  Muse        │ ◄─────────────────► │  你的 Windows 電腦          │
│  （雲端）     │   加密通道            │                             │
│              │                     │  ┌───────────────────────┐  │
│  分工＋驗證   │                     │  │ MuseBridgeTray        │  │
│  ＋回報       │                     │  │ （Tray，看門狗）       │  │
│              │                     │  └───────────┬───────────┘  │
│              │                     │              │               │
│              │                     │  ┌───────────▼───────────┐  │
│              │                     │  │ JupyterLab            │  │
│              │                     │  │ （本機執行環境）       │  │
│              │                     │  └───────────────────────┘  │
└──────┬───────┘                     └─────────────────────────────┘
       │
       │ 難的 coding（Muse 直接做不了的）
       ▼
┌──────────────┐
│  agy -p      │  （燒 agy Pro 池）
│  headless    │
└──────────────┘

       │ 簡單的／看圖的任務
       ▼
┌──────────────┐
│  網頁版       │  （燒網頁版額度）
│  Gemini      │
└──────────────┘
```

三個額度池各燒各的，互不混用：

| 池 | 用途 | 燒什麼 |
|---|---|---|
| Muse（Muse 訂閱） | 分工、驗證、回報，以及本機工作（經 local Jupyter 直接做） | Muse 訂閱額度 |
| agy Pro 池 | 難的 coding（Muse 直接做不了的） | agy Pro 池額度 |
| 網頁版 Gemini | 簡單的、不依賴本機的任務、看圖 | 網頁版額度 |

派工前怎麼選，走哪一池，見 [docs/quota-routing.md](docs/quota-routing.md)。

## Skills（自訂斜線 skill）

本專案目前有 **3 個 skill**（`call-agy`、`fix-bridge`、`run-muse-local`）。第 4 個 `call-gemini-web` 尚未收進 repo，目前派工規範見 [docs/call-gemini-web.md](docs/call-gemini-web.md)。

**不用另外手動安裝 skill。** 只要把整個 repo 貼給你的 Muse，Muse 就會直接讀 `skills/*/SKILL.md`，照著裡面的流程帶你走。

| Skill | 觸發句（例子） | 它會做的事 |
|---|---|---|
| `fix-bridge` | 「修一下我的 Windows 連線」、「Tray 怎麼是黃的」 | 一個流程走完檢查＋修復：依序測 Tailscale → Jupyter 登入 → Tray 狀態 → kernel 數，定位斷點，修那一段，修完再測一次驗收 |
| `call-agy` | 「派 agy 寫這個」 | 先問模型／檔位（直接列出選項；已直接指定就不用問） → 等你確認完整清單 → 寫 prompt file → 單行 `-p` 加 WMI wrapper（隱藏視窗）派工 → 讀 EXIT 檔驗收 → 回報證據 |
| `run-muse-local` | 「在電腦上跑這段」 | Muse 在本機電腦上工作的操作手冊：經 driver 下指令、短任務跑 kernel、長任務走 WMI 加狀態檔、跑完看 kernel 數 |

**安裝不是一個獨立的 skill。**要裝新電腦時，跑 `fix-bridge` 流程內的安裝分支：照 [docs/install-steps.md](docs/install-steps.md) 的 10 步完整操作流程，一步一步檢查與安裝。

## 佔位符

本專案的程式碼與文件裡，凡是每台電腦、每個人都不一樣的值，一律只留佔位符，絕不寫死、絕不進版控。安裝或使用時，把佔位符換成你自己的值，填在本機設定檔裡。

| 佔位符 | 填什麼 | 填在哪裡 |
|---|---|---|
| `<tailscale-ip>` | 你的 Windows 電腦在 Tailscale 上的 IP | 本機設定檔、Jupyter 連線設定 |
| `<GitHub 帳號>` | 你的 GitHub 帳號 | Repo 位置（`<GitHub 帳號>/MuseForWindows`）、發版資訊 |
| `<工作區路徑>` | 派工時 prompt file 所在的工作區路徑 | agy 派工的單行 `-p` 指令裡 |

其他每人不同的值也一樣處理：Jupyter 密碼、Google 帳號、PC 使用者名稱，一律留在各自電腦上，不共用、不進 repo。Jupyter 密碼走文字檔交接，不貼在對話裡。

## 文件

`docs/` 底下共 10 份文件，每份都寫：前置條件／輸入、步驟／規則／輸出、自我檢查／驗收。

| 文件 | 內容 |
|---|---|
| [docs/install-steps.md](docs/install-steps.md) | 安裝的唯一入口：10 步完整操作流程（Python → Tailscale → venv＋JupyterLab → 密碼 → 編譯 Tray → 三個排程 → 三條防火牆規則 → 桌面 bat → config.json → check-all），人動手、Muse 帶路檢查 |
| [docs/architecture.md](docs/architecture.md) | 全圖：三池額度、一條通道（本地 Jupyter）、Tray／看門狗 |
| [docs/quota-routing.md](docs/quota-routing.md) | 什麼任務走哪一池、決策樹、每次派工前確認清單 |
| [docs/call-agy.md](docs/call-agy.md) | agy `-p` 派工：派工前問模型／檔位（直接列出選項）、prompt-file 模式、EXIT 檔、隱藏視窗 |
| [docs/call-gemini-web.md](docs/call-gemini-web.md) | 網頁版 Gemini 派工：選擇器確認、簡單任務限定、太難先問再退 |
| [docs/tailscale.md](docs/tailscale.md) | Tailscale 安裝、測通方式、防火牆 |
| [docs/jupyter.md](docs/jupyter.md) | driver／kernel 使用、連接埠、kernel 清理、WMI 長任務 |
| [docs/tray.md](docs/tray.md) | Tray 行為規格、排程、看門狗、暫停檔、結束語意 |
| [docs/desktop-automation.md](docs/desktop-automation.md) | 實驗性：Cua Driver／agent-desktop 評估（不列入首版） |
| [docs/browser.md](docs/browser.md) | 雲端瀏覽器優先 |

## 授權與安全

- 授權：MIT License，見 [LICENSE](LICENSE)（Copyright (c) 2026 will095614）。
- 安全規則：見 [SECURITY.md](SECURITY.md)。密碼、token、API key 一律不進 repo。
- 本專案不承諾「在另一台電腦上裝了就一定通」：那台電腦的 Tailscale、Python、防火牆環境不同，教學文件裡有排查步驟，請按步驟檢查。
- Release 只放原始碼與安裝說明，不放 exe（exe 由使用者自行在 PC 編譯）。
