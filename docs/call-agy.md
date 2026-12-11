# 叫 agy 派工（call-agy）

本文件說明如何用 `agy -p` headless 派工給 agy：派工前問模型／檔位（直接列出選項）、prompt-file 模式、隱藏視窗、EXIT 檔驗收。

## 什麼時候派／什麼時候不派

**派工是升級，不是預設。** 派之前先問自己一句：這件事 Muse 自己經 local Jupyter 做得了嗎？

- **不派**：本機小任務（寫小程式、跑指令、讀寫本機檔案）——走 `run-muse-local` 直接做，不要派工、不要問檔位。
- **派**：難的 coding（大重構、複雜邏輯、批次任務），Muse 自己直接做不了的，才派 agy。

能直接做的事，不要繞去 agy。每次派工約 1.6 萬 input tokens 固定開銷，適合批次任務，不要為了一句話派一次。

## 前置條件／輸入

- 任務清單：要 agy 做的事，已逐項彙整。
- 使用者當次是否已直接指定模型／檔位（已指定就不用再問）。
- agy 已安裝在 Windows 電腦上，且已登入過一次（CLI 用快取憑證）。安裝做法見 [docs/install-steps.md](install-steps.md) 前置條件：在 PowerShell 跑官方安裝指令 `irm https://antigravity.google/cli/install.ps1 | iex`（裝到 `%LOCALAPPDATA%\agy\bin`），重開 PowerShell 後用 `agy --version` 與 `agy models` 確認，第一次跑 `agy` 在瀏覽器用 Google 帳號登入一次。**沒裝 agy 就不要派工**：先請使用者照前置條件裝好，`agy --version` 有反應才派。
- 本機 Jupyter 通道正常（派工走 WMI 起 PowerShell wrapper，經本機執行）。

## 步驟／規則／輸出

### 派工前問模型／檔位：直接列出選項

**派工前問使用者要用哪個模型／檔位，並直接列出選項讓他選。使用者當次已經直接指定了就不用問。**檔位就是模型 ID 本身（以 `agy models` 當下列表為準）：Orchestrator Neon（`gemini-pro-orchestrator-neon`，無檔位、不接受 `--effort`）、Gemini 4 Neon 低／中／高／xhigh（`gemini-4-neon-low`／`gemini-4-neon-medium`／`gemini-4-neon-high`／`gemini-4-neon-xhigh`）、Gemini 4 Hydrogen 低／中／高／xhigh、Gemini 4 Carbon 低／中／高。**要 xhigh 就直接選 `gemini-4-neon-xhigh`，不要加 `--effort xhigh`（實測會報錯說衝突）。**不要把網頁版的三檔套到 agy 上。

| 平台 | 模型 | 思考程度 |
|---|---|---|
| agy `-p`（本地 CLI） | 問使用者，直接列出選項（Orchestrator Neon、Gemini 4 Neon／Hydrogen／Carbon 各檔位；或用當次已直接指定的） | 檔位就是模型 ID（見上）；`--effort` 不能加在有檔位的模型或 orchestrator 上 |
| 網頁版 Gemini | Hydrogen／Neon（Carbon 鎖付費牆，**不可選**） | 低／中／高，三檔（派工前問使用者） |
| agy IDE（使用者手動貼） | Neon | extra high（使用者在 IDE 裡自己選，CLI 派不到 IDE 對話） |

### 派工流程

1. **問模型／檔位**：使用者當次已直接指定就不用問；沒指定就先問，**並直接列出選項**（見上表），等使用者選了才派。
2. **等使用者確認完整清單**：派工前等使用者確認說完，逐項彙整清單，待他確認完整才發送。清單不完整就不派。
3. **寫 prompt file**：把當次的完整 prompt 寫成一個 prompt file（例如 `_prompt.md`），放在工作區路徑下。prompt 內容每次都不一樣，沒法預寫。
4. **單行 `-p` 叫它讀檔**：multiline prompt 當 `-p` 參數會壞（exit 2），用 stdin 傳也不行。可用模式只有短單行：
   ```
   -p 'Read _prompt.md in <工作區路徑> and follow it exactly.'
   ```
5. **WMI 起 PowerShell wrapper**：經 WMI `Win32_Process Create` 起 PowerShell wrapper 執行 agy，wrapper 寫 EXIT 狀態檔回報。**派工一律用隱藏視窗（`-WindowStyle Hidden`）**：可見的 PowerShell 視窗若被使用者關掉，整個派工隨之中斷，log 也寫不出來。
6. **讀 EXIT 檔驗收**：派工結束後讀 EXIT 狀態檔，確認成功或失敗。
7. **回報證據**：回報時附上 PID／commit／bytes 等證據，不要只說「做好了」。

### WMI wrapper 與 EXIT 檔規格

wrapper 是個小 PowerShell 腳本，標準寫法如下（檔名例如 `_agy_wrapper.ps1`，放工作區路徑下；log 與 EXIT 檔也放同一個資料夾）：

```powershell
# _agy_wrapper.ps1：跑 agy -p，寫 log 與 EXIT 狀態檔
$ErrorActionPreference = 'Continue'
Set-Location <工作區路徑>
& 'C:\Users\<使用者名稱>\AppData\Local\agy\bin\agy.exe' -p 'Read _prompt.md in <工作區路徑> and follow it exactly.' --model <模型 ID> *>&1 | Tee-Object -FilePath <工作區路徑>\agy.log -Encoding utf8
"RC=$LASTEXITCODE" | Out-File -FilePath <工作區路徑>\EXIT-<任務>.txt -Encoding utf8
Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz' | Out-File -FilePath <工作區路徑>\EXIT-<任務>.txt -Encoding utf8 -Append
```

- EXIT 檔名：`EXIT-<任務>.txt`（任務名自取，每次派工用不同名字，避免跟上次的混淆）。
- EXIT 檔內容：第一行 `RC=<數字>`（0 是成功），第二行 ISO-8601 完成時間。驗收只認這個檔案，不要用 log 的最後一行猜。
- 派工前先刪掉（或改名備份）同名的舊 EXIT 檔，否則驗收會把上次殘留的 `RC=0` 誤認成這次的結果。
- 另一種寫法：如果不想另外寫 wrapper，可直接用 repo 內建的 `jupyter/wmi-run.ps1` 起 agy（它本身就是 WMI＋狀態檔的通用工具），驗收改讀它寫的 `wmi-task-status.json` 裡的 `exit_code`。兩種寫法只能選一種，不要混著驗。

### 已驗證的事實

- `agy -p` 是 headless 模式；檔位就是模型 ID（`agy models` 列表為準）；`--effort` 不能加在有檔位的模型或 orchestrator 模型上。
- 每次約 1.6 萬 input tokens 固定開銷，適合批次任務。
- CLI 與 IDE 對話是分開儲存的：`--conversation <IDE id>` 會回 `not_found`，派不到 IDE 對話；給 IDE agent 的指令只能由使用者自己貼上。

### 禁止事項

- 不要把 multiline prompt 直接當 `-p` 參數傳。
- 不要用 stdin 傳 prompt。
- 不要用可見視窗派工。
- 不要在使用者還沒確認完整清單前就派工。
- 不要把網頁版的低／中／高三檔套到 agy `-p` 上，也不要追問 agy `-p` 的思考程度（沒有另外的選項）。

### agy 憑證過期了怎麼辦

agy 的登入憑證是存在 Windows 電腦上的快取，過期後派工會失敗（例如回報登入過期、憑證失效、要重新驗證）。恢復方法：

1. 請使用者在他的 Windows 電腦上重新互動登入一次 agy（打開 agy 完成一次登入），登入留在 agy 裡面，Muse 不會替他登入。
2. 登入完成後，再重跑一次派工流程（寫 prompt file → 單行 `-p` → WMI wrapper → 讀 EXIT 檔驗收）。
3. 注意：CLI 與 IDE 的對話是分開儲存的；重新登入不會把 CLI 派工改派到 IDE 對話，給 IDE agent 的指令仍然只能由使用者自己貼上。

## 自我檢查／驗收

- 派工前問了模型／檔位（或確認使用者當次已直接指定），問的時候直接列出了選項，沒有抄網頁版的三檔。
- prompt 是寫成 prompt file 再用單行 `-p` 叫 agy 讀檔，沒有直接傳 multiline prompt。
- WMI wrapper 有加 `-WindowStyle Hidden`，沒有彈出可見視窗。
- 派工後讀了 EXIT 狀態檔，並回報了 PID／commit／bytes 證據。
- 煙霧驗收：問模型／檔位並直接列出選項、隱藏視窗、EXIT 檔與證據，三項都通過才算派工流程驗證完成。
