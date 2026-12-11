# 安裝步驟（install-steps）

本專案沒有安裝程式，全部照以下步驟手動操作。這份文件是設定一台 Windows 電腦的唯一入口：從頭照順序做到尾，做完第 10 步驗收通過才算裝好。

## 最重要的規則：一步失敗就停住

- **某一步失敗，立刻停下來，不要繼續做後面的步驟。** 後面的步驟都假設前面的步驟已經成功，跳過失敗的步驟只會讓問題更難找。
- 每一節都寫了四件事：(a) 要貼上的指令、(b) 成功的樣子、(c) 常見失敗與修法、(d) 修好後重跑哪一步。
- 修好後**只重跑失敗的那一步**（該節的 (d) 會寫），不用從第 1 步全部重來。
- 只有一種設定：每個人在自己的 Windows 電腦上都走同一套完整步驟，沒有分級、沒有別的模式。

## 前置條件／輸入

- 一台 Windows 電腦，你是這台電腦的系統管理員（能按右鍵「以系統管理員身分執行」，UAC 詢問按「是」）。
- 已經把本專案的檔案放到電腦上（repo 資料夾，裡面有 `musebridge/`、`jupyter/`、`scripts/`）。
- 一個 PowerShell 視窗。**第 6、7 步必須用系統管理員 PowerShell**（按 `Win + X` →「Windows PowerShell（系統管理員）」或「終端機（系統管理員）」；沒有這個選項時，在開始功能表搜尋 PowerShell → 按右鍵 →「以系統管理員身分執行」）；第 3、5 步需寫入 `C:\` 根目錄，也建議用系統管理員 PowerShell（全程用系統管理員 PowerShell 最省事）。
- **Antigravity CLI（`agy`）**：第 10 步的驗收會檢查它，沒裝就過不了，開始之前先裝好（不用等到第 10 步才發現）。在 PowerShell 貼上官方安裝指令（裝到 `%LOCALAPPDATA%\agy\bin`）：

  ```powershell
  irm https://antigravity.google/cli/install.ps1 | iex
  ```

  裝完**關掉 PowerShell 再重開一個**（PATH 要新視窗才生效），驗證：

  ```powershell
  agy --version
  agy models
  ```

  兩個都要有反應。然後第一次跑 `agy`，照指示在瀏覽器用 Google 帳號登入一次（登入憑證存在你電腦上，之後派工都用它；登入過期時派工會失敗，恢復方法見 [docs/call-agy.md](call-agy.md)）。
  - **裝完找不到 `agy`：** 關掉 PowerShell 再重開一個（剛裝好 PATH 還沒刷新）；還是找不到，檢查 `%LOCALAPPDATA%\agy\bin\agy.exe` 是否存在，存在就把那個資料夾加進 PATH 再重開 PowerShell。
- 下面出現的 `<tailscale-ip>`、`C:\MuseBridge`、`C:\jupyter-env`、`8888` 都是固定寫法：路徑與連接埠照抄，IP 換成你自己的 Tailscale IP。

---

## 第 1 步：檢查 Python

### (a) 指令

在 PowerShell 貼上：

```powershell
py --version
python --version
```

### (b) 成功的樣子

其中至少一個印出 `Python 3.9` 或更新的版本，例如 `Python 3.12.4`。`py` 和 `python` 只要有一個能用就可以，後面第 3 步用能用的那一個。

### (c) 常見失敗與修法

- **打 `python --version` 後印出 `Python was not found... Microsoft Store`，或跳出 Microsoft Store 視窗：** 這是 Windows 內建的程式捷徑，不代表 Python 真的裝好了。關掉商店，照下面裝真正的 Python：
  1. 打開 <https://www.python.org/downloads/>，下載最新版 Python 安裝檔。
  2. **安裝時一定要勾選 Add python.exe to PATH**（在安裝畫面下方），否則後面會找不到 Python。
  3. 裝好後**關掉 PowerShell 再重開一個**（PATH 要新視窗才生效），重跑本步的兩個指令。
- **兩個指令都說找不到（`py` / `python` 不是內部或外部命令）：** 同上，照上面三點從 python.org 安裝。
- **版本是 Python 3.8 或更舊：** 太舊不能用。從 python.org 裝新版（可直接覆蓋安裝），裝好重開 PowerShell 再驗。

### (d) 失敗後重跑

修好後重跑**第 1 步**。通過才能做第 2 步。

---

## 第 2 步：檢查 Tailscale

### (a) 指令

先確認你有 Tailscale 帳號並已登入連線，再貼上（第二句讓 Tailscale 在背景自己維持連線；若報權限不足，請在系統管理員 PowerShell 執行）：

```powershell
tailscale ip -4
tailscale up --unattended=true
```

連上後，**請你的 Muse 把兩台裝置的 Tailscale 金鑰設為永久**（見 [docs/tailscale.md](tailscale.md)「把兩台裝置的金鑰設為永久」一節）：跟 Muse 說一聲，Muse 會自己開瀏覽器到 Tailscale 管理後台，把你的 Windows 電腦和 Muse 虛擬機的金鑰過期都關掉。

### (b) 成功的樣子

- `tailscale ip -4` 印出一組 `100.x.x.x` 的 IP，例如 `100.64.1.23`。這就是你的 Tailscale IP，**記下來**，第 9 步填 `config.json` 時要用。
- `tailscale up --unattended=true` 沒有印出錯誤訊息。
- 兩台裝置（Windows 電腦＋Muse 虛擬機）在 Tailscale 管理後台都已設為金鑰不過期（`Key expiry disabled`）。

### (c) 常見失敗與修法

- **還沒有 Tailscale 帳號：** 先註冊一個免費帳號再繼續：到 <https://login.tailscale.com/> 註冊，註冊完再下載安裝。不要先裝了才發現沒帳號可登。
- **`tailscale` 找不到（沒裝 Tailscale，或剛裝好還沒刷新 PATH）：** 到 <https://tailscale.com/download> 下載安裝；如果剛裝好卻找不到指令，**關掉 PowerShell 再重開一個**，登入你的 Tailscale 帳號等它顯示 Connected，再重跑本步。
- **已安裝但顯示 Logged out（登出狀態）：** 不用重裝，登入就好。執行 `tailscale login`，或打開 Tailscale App 登入你的帳號，等它顯示 Connected，再重跑本步。
- **已登入但 `tailscale ip -4` 印不出 IP（還沒連上）：** 檢查網路、確認 Tailscale 服務在跑，等它顯示 Connected，再重跑本步。
- **`tailscale up --unattended=true` 報權限不足或失敗：** 改用系統管理員 PowerShell 重跑這一句；如果仍然失敗，不影響後面的步驟，但要記得之後手動檢查 Tailscale 是否還連著。
- **忘記關掉金鑰過期：** Tailscale 裝置的金鑰預設 180 天過期，過期那天隧道會無聲無息斷掉。**兩台裝置（Windows 電腦＋Muse 虛擬機）都要改成永久**，做法見 [docs/tailscale.md](tailscale.md)。

### (d) 失敗後重跑

修好後重跑**第 2 步**。拿到 `100.x.x.x` 的 IP 才能做第 3 步。

---

## 第 3 步：建立虛擬環境並安裝 JupyterLab

### (a) 指令

在 PowerShell 貼上（`py` 是第 1 步確認能用的那一個；如果 `py` 不能用，改成 `python`）：

```powershell
py -m venv C:\jupyter-env
C:\jupyter-env\Scripts\python.exe -m pip install --quiet --upgrade pip
C:\jupyter-env\Scripts\python.exe -m pip install --quiet jupyterlab
```

第一句建立虛擬環境，第二句升級 pip，第三句安裝 JupyterLab。第一次下載安裝要幾分鐘，畫面沒動靜是正常的，等它跑完。

### (b) 成功的樣子

三句都沒有報錯。接著驗證虛擬環境完整，貼上：

```powershell
C:\jupyter-env\Scripts\python.exe --version
C:\jupyter-env\Scripts\jupyter.exe --version
```

兩個指令都要印出版本號，例如 `Python 3.12.4` 和 `jupyter core : 5.x` 一類的輸出。**兩個都回應才算完整**，只存在資料夾不算。

### (c) 常見失敗與修法

- **`py -m venv` 報錯（例如權限不足）：** 用系統管理員 PowerShell 重跑本步。`C:\` 根目錄寫入需要管理員權限。
- **pip 安裝失敗（網路錯誤、timeout）：** 檢查網路是否正常，再重跑第二、三句即可，不用重建虛擬環境。
- **資料夾 `C:\jupyter-env` 已經存在，但裡面的 `Scripts\python.exe` 或 `Scripts\jupyter.exe` 不存在、或 `--version` 跑不起來：** 這是建到一半的殘缺虛擬環境，**不要只憑資料夾存在就當它能用**。整包刪掉重建：

  ```powershell
  Remove-Item C:\jupyter-env -Recurse -Force
  py -m venv C:\jupyter-env
  C:\jupyter-env\Scripts\python.exe -m pip install --quiet --upgrade pip
  C:\jupyter-env\Scripts\python.exe -m pip install --quiet jupyterlab
  ```

  刪掉重建後再跑一次本節 (b) 的兩個驗證指令。
- **虛擬環境已存在且兩個 `--version` 都正常：** 跳過建立，直接跑第二、三句確認 JupyterLab 已裝好即可。

### (d) 失敗後重跑

修好後重跑**第 3 步**（殘缺時含刪除重建）。兩個 `--version` 都正常才能做第 4 步。

---

## 第 4 步：設定 Jupyter 登入密碼

### (a) 指令

在 PowerShell 貼上：

```powershell
C:\jupyter-env\Scripts\jupyter.exe lab password
```

它會請你輸入一組密碼，**輸入時不會顯示字元**，要輸入兩次（第二次是確認）。請自行設定**至少 8 個字元**的密碼（`jupyter lab password` 本身不會擋短密碼，安全起見請務必設滿 8 個字元以上）。這組密碼只存在你電腦上，Muse 每次連線都要用它登入，請記好。

### (b) 成功的樣子

兩次輸入一致後，會印出 `Wrote hashed password to ...` 且不報錯。接著驗證雜湊真的寫進去了，貼上：

```powershell
C:\jupyter-env\Scripts\jupyter.exe --config-dir
```

它會印出 Jupyter 設定目錄（通常是 `C:\Users\<你的使用者名稱>\.jupyter`）。打開該目錄下的 `jupyter_server_config.json`，確認裡面有 `IdentityProvider` → `hashed_password`，值以 `argon2:` 或 `sha1:` 開頭。**雜湊出現在這個檔案裡才算設好**，只跑完指令不算。

版本對照（寫錯檔案的話 Jupyter 讀不到密碼，登入會一直失敗）：

| jupyter_server 版本 | 雜湊寫在哪裡 |
|---|---|
| 2 以上 | `jupyter_server_config.json` 的 `IdentityProvider.hashed_password` |
| 1.x | `jupyter_server_config.json` 的 `ServerApp.password` |
| 沒裝 jupyter_server（舊式 notebook） | `jupyter_notebook_config.json` 的 `NotebookApp.password` |

查版本：`C:\jupyter-env\Scripts\python.exe -c "import jupyter_server; print(jupyter_server.__version__)"`。

### (c) 常見失敗與修法

- **兩次輸入的密碼不一致：** 重跑本步的指令，再輸入一次。
- **設了少於 8 個字元的短密碼：** `jupyter lab password` 本身不會報錯攔截，但安全起見請重跑本步換成至少 8 個字元的密碼。
- **雜湊沒出現在設定檔裡：** 可能是 `jupyter lab password` 沒寫進去。先確認上面版本對照表，檢查對應的檔案與欄位；確認寫錯位置就重跑本步。
- **忘記密碼或要換密碼：** 重跑本步就是重設密碼的程序，不用重做其他步驟。**密碼換了之後，交給 Muse 的密碼檔也要重新交一次**（見第 9 步與 README「密碼交接」一節），否則 Muse 會登不進去；新密碼要等 Jupyter 重新啟動才生效（重開 Tray 或重開機）。

### (d) 失敗後重跑

修好後重跑**第 4 步**。雜湊驗證通過才能做第 5 步。

---

## 第 5 步：編譯 Tray（MuseBridgeTray.exe）並寫入設定檔

### (a) 指令

前置條件：電腦上有 .NET Framework 的 `csc.exe`（Windows 10 / 11 通常已內建 .NET Framework 4.x，內含 `csc.exe`，不需另裝 Visual Studio；若找不到再補裝 .NET Framework 4.8）。

打開命令提示字元（`Win + R` → 輸入 `cmd` → Enter）或 PowerShell，切到 repo 的 `musebridge` 資料夾後執行編譯指令：

```cmd
cd C:\MuseForWindows\musebridge
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe /out:MuseBridgeTray.exe /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Windows.Forms.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Drawing.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Web.Extensions.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Management.dll MuseBridgeTray.cs
```

**四個參照（`/reference`）須用完整路徑，只寫檔名會編譯失敗。** 也不要只寫 `csc /target:winexe` 不加參照，那樣編不出來。

編好後，把執行檔放到固定位置（Tray、排程、看門狗都認這個位置）。在**系統管理員身分**的 PowerShell 貼上：

```powershell
New-Item -ItemType Directory -Force -Path C:\MuseBridge | Out-Null
Copy-Item C:\MuseForWindows\musebridge\MuseBridgeTray.exe C:\MuseBridge\MuseBridgeTray.exe -Force
```

（如果 `Copy-Item` 說找不到來源，先確認 `C:\MuseForWindows\musebridge\MuseBridgeTray.exe` 是否已編譯成功。）

接著寫入 Tray 設定檔（**必做，不可跳過**）。開機、你還沒登入的時候，第 6 步的 Boot 排程會先把 Tray 叫起來；那時候是 S4U 環境，系統不一定會告訴 Tray 你的個人目錄在哪，Jupyter 就找不到密碼設定檔（`.jupyter\jupyter_server_config.json`），結果是 Tray 在、Jupyter 在，但密碼登不進去。所以安裝當下就要把你的個人目錄寫死進設定檔——安裝時你是登入狀態，`$env:USERPROFILE` 一定是對的。在同一個系統管理員 PowerShell 貼上：

```powershell
@{ UserProfile = $env:USERPROFILE } | ConvertTo-Json | Set-Content -Path C:\MuseBridge\MuseBridgeTray.settings.json -Encoding utf8
Get-Content C:\MuseBridge\MuseBridgeTray.settings.json
```

第二句會印出檔案內容（`ConvertTo-Json` 印的是多行縮排的 JSON，不是單行），裡面要有 `"UserProfile": "C:\\Users\\<你的帳號>"`（帳號換成你自己的）。**不要手打 JSON**，`ConvertTo-Json` 會自己處理反斜線跳脫，手打容易少一個 `\` 讓檔案壞掉。

### (b) 成功的樣子

- 編譯結束沒有錯誤訊息，`musebridge` 資料夾裡出現了 `MuseBridgeTray.exe`。
- 複製後 `C:\MuseBridge\MuseBridgeTray.exe` 存在。驗證：

  ```powershell
  Test-Path C:\MuseBridge\MuseBridgeTray.exe
  ```

  印出 `True` 才算完成。
- 設定檔 `C:\MuseBridge\MuseBridgeTray.settings.json` 存在，裡面的 `UserProfile` 是你的個人目錄（`C:\Users\<你的帳號>`）。驗證就是上面 `Get-Content` 印出的 JSON 內容。

### (c) 常見失敗與修法

- **`csc.exe` 找不到：** 先確認 `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` 是否存在；若系統缺少 .NET Framework 4.x，先安裝 .NET Framework 4.8 Runtime（或在「開啟或關閉 Windows 功能」啟用 .NET Framework 4.8），再重跑本步。
- **編譯錯誤提到找不到某個組件（assembly）：** 通常是某個 `/reference` 路徑寫錯或漏了。把上面整句指令原樣再貼一次，不要自己刪減參照。
- **複寫失敗（檔案被鎖住）：** Tray 正在執行中，先停掉它再複寫：

  ```powershell
  Get-Process -Name "MuseBridgeTray" -ErrorAction SilentlyContinue | Stop-Process -Force
  ```

  等幾秒再重跑 `Copy-Item` 那一句。
- **重編新版 Tray（之後更新時）：** 一樣先停掉正在跑的 Tray（上一點的指令），再編譯、再複寫。設定檔不用重寫（`UserProfile` 不會變），除非你換了 Windows 帳號。
- **登入前啟動後 Jupyter 密碼登不進：** 先檢查 `C:\MuseBridge\MuseBridgeTray.settings.json` 還在不在、裡面的 `UserProfile` 是不是你的個人目錄（`Get-Content` 看一下）。不對或不見了，就重跑本步寫設定檔那一句（`@{ UserProfile = $env:USERPROFILE } | ConvertTo-Json | ...`），寫完重開 Tray。**不要手打 JSON**，手打容易少反斜線。

### (d) 失敗後重跑

修好後重跑**第 5 步**。`Test-Path` 印出 `True`、且設定檔裡的 `UserProfile` 是你的個人目錄，才能做第 6 步。

---

## 第 6 步：建立三個排程任務（需要系統管理員 PowerShell）

> **本步必須在系統管理員 PowerShell 裡執行。** 一般 PowerShell 建登入前排程會失敗。

### (a) 指令

依序貼上三組指令。**三個排程都要加 `-Settings`**：沒有這一行，Windows 預設是「用電池時不啟動、拔掉插頭會停掉、長駐任務 72 小時後砍掉」——筆電用電池時 Tray 起不來，Boot 那個長駐任務每三天會被砍一次（看門狗會救回來，但跑到一半的東西救不回來）。**注意：時限要寫 `([TimeSpan]::Zero)`，寫 `(TimeSpan.Zero)` 會報錯**（PowerShell 不認這種寫法，實測過），不要漏掉方括號。

第一組：登入後 30 秒啟動 Tray（MuseBridge-Login，最高權限）：

```powershell
$action = New-ScheduledTaskAction -Execute C:\MuseBridge\MuseBridgeTray.exe
$trigger = New-ScheduledTaskTrigger -AtLogOn
$trigger.Delay = "PT30S"
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Login" -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
```

第二組：開機、登入前 headless 啟動 Jupyter（MuseBridge-Boot，S4U、最高權限）：

```powershell
$actionBoot = New-ScheduledTaskAction -Execute C:\MuseBridge\MuseBridgeTray.exe -Argument "--headless"
$triggerBoot = New-ScheduledTaskTrigger -AtStartup
$principalBoot = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest
$settingsBoot = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Boot" -Action $actionBoot -Trigger $triggerBoot -Principal $principalBoot -Settings $settingsBoot -Force
```

第三組：看門狗每分鐘檢查 Tray 心跳（MuseBridge-Watchdog，最高權限）：

```powershell
schtasks.exe /create /tn MuseBridge-Watchdog /tr 'C:\MuseBridge\MuseBridgeTray.exe --watchdog' /sc minute /mo 1 /rl HIGHEST /f
Set-ScheduledTask -TaskName "MuseBridge-Watchdog" -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero))
```

看門狗繼續用 `schtasks.exe` 建，因為它的 `/sc minute` 是唯一一句就能表達「每分鐘、永遠跑下去、沒有期限」的寫法；PowerShell 的重複觸發器要另外寫 `RepetitionDuration` 才有期限，寫法反而複雜。`schtasks.exe` 沒有改電池／時限的開關，所以建完再用 `Set-ScheduledTask` 補上同一組 `-Settings`（設定值跟上面兩組完全一樣）。

### (b) 成功的樣子

三組指令都不報錯。接著驗證三個排程都真的存在，貼上：

```powershell
schtasks /query /tn MuseBridge-Login
schtasks /query /tn MuseBridge-Boot
schtasks /query /tn MuseBridge-Watchdog
```

三個都要印出任務資訊（任務名稱、狀態等）。**查不到就是沒建成功**，不算完成。再驗證三個排程的設定真的改過了（不是 Windows 預設值），貼上：

```powershell
Get-ScheduledTask -TaskName "MuseBridge-Login","MuseBridge-Boot","MuseBridge-Watchdog" | ForEach-Object { $_.TaskName + ": DisallowStartIfOnBatteries=" + $_.Settings.DisallowStartIfOnBatteries + " StopIfGoingOnBatteries=" + $_.Settings.StopIfGoingOnBatteries + " ExecutionTimeLimit=" + $_.Settings.ExecutionTimeLimit }
```

三行都要是 `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`。如果看到 `True` 或 `PT72H`，就是那一組的 `-Settings` 沒加上去，不算完成。

### (c) 常見失敗與修法

- **報錯說權限不足／拒絕存取：** 你不是用系統管理員 PowerShell。關掉目前的視窗，用系統管理員身分重開 PowerShell，再重跑本步。
- **設定檢查發現某個排程還是預設值（`DisallowStartIfOnBatteries=True` 或 `ExecutionTimeLimit=PT72H`）：** 那一組的 `-Settings` 沒加上去。重跑本步該排程的那一組指令（看門狗就重跑 `Set-ScheduledTask` 那一句），再查一次設定。注意檢查的是 `DisallowStartIfOnBatteries`（要是 `False`），不要查 `AllowStartIfOnBatteries`（那個屬性不存在，永遠印空白）。
- **某個排程已存在（重跑本步時）：** 上面的指令有 `-Force`（前兩個）與 `/f`（看門狗），會直接覆蓋同名排程，不用先刪。
- **`schtasks /query` 查不到剛建的排程：** 建立指令可能靜悄悄失敗了。重跑本步該排程的那一組指令，再查一次；還是查不到就檢查是不是管理員身分、以及 `C:\MuseBridge\MuseBridgeTray.exe` 是否存在（第 5 步的驗證）。
- **開機後 Tray 沒自己起來：** 先確認三個排程都存在（本節 (b)）；再看第 5 步的 exe 是否在 `C:\MuseBridge\`，以及第 8 步的手動備援檔能不能叫起 Tray。

### (d) 失敗後重跑

修好後重跑**第 6 步**（只重跑失敗的那一組指令也可以，但最後三個 `schtasks /query` 都要通過、且三個排程的設定檢查都要是 `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`）。三個排程都查得到、設定都對，才能做第 7 步。

---

## 第 7 步：建立三條防火牆規則（需要系統管理員 PowerShell）

> **本步必須在系統管理員 PowerShell 裡執行。** 一般 PowerShell 建系統防火牆規則會失敗。

### (a) 指令

依序貼上三條。先刪同名舊規則再建（避免沿用舊的錯誤規則），三條都用 port 8888。注意：port 8889 不是自動備援——Tray 只綁一個埠（預設 8888，不會自動退到 8889），這三條規則也只開 8888；8889 只是將來手動改 Tray `Port` 設定時的備用埠，改了要回來這一步同步改規則。

第一條：只放行 Tailnet（MuseBridge-Allow-Tailnet）：

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress "100.64.0.0/10","127.0.0.1" -Action Allow
```

第二條：擋下區網（MuseBridge-Block-LAN）：

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress "10.0.0.0/8","172.16.0.0/12","192.168.0.0/16" -Action Block
```

第三條：擋下公開網路（MuseBridge-Block-Public）：

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress Any -Action Block -Profile Public
```

### (b) 成功的樣子

三條都不報錯。接著驗證三條規則都真的存在，貼上：

```powershell
Get-NetFirewallRule -DisplayName "MuseBridge-*"
```

要看到三條規則都列出來。重點檢查：

- `MuseBridge-Allow-Tailnet` 是 Allow，遠端位址含 `100.64.0.0/10` 與 `127.0.0.1`。
- `MuseBridge-Block-LAN` 是 Block，遠端位址是三個私人區網網段（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`），**不含** `100.64.0.0/10` Tailnet 網段。
- `MuseBridge-Block-Public` 是 Block，且**只套用在 Public 設定檔**。

### (c) 常見失敗與修法

- **報錯說權限不足：** 不是用系統管理員 PowerShell。關掉視窗，用系統管理員身分重開，再重跑本步。
- **規則建完但 `Get-NetFirewallRule` 查不到：** 建立失敗了。重跑本步對應的那一條；還是查不到就檢查 PowerShell 是否為管理員身分。
- **為什麼 Block-Public 一定要限縮在 Public 設定檔：** Windows 防火牆裡 Block 優先於 Allow。如果 Block-Public 不限設定檔，它會連 Tailscale 的流量一起擋掉，Muse 就連不進來了。Tailscale 網卡是 Private 設定檔，所以只擋 Public 設定檔的 Block-Public 不會擋到 Tailnet。**不要把 `-Profile Public` 拿掉，也不要把 Block-Public 改成不分設定檔。**
- **為什麼 Block-LAN 只列三個私人網段：** 同樣是 Block 優先於 Allow 的原因。清單裡絕對不能出現 `100.64.0.0/10`，否則 Tailnet 會被自己的 Block 規則擋掉。

### (d) 失敗後重跑

修好後重跑**第 7 步**（只重跑失敗的那一條也可以，但最後 `Get-NetFirewallRule` 要看到三條）。三條規則都查得到才能做第 8 步。

---

## 第 8 步：建立桌面手動備援啟動檔

### (a) 指令

在桌面新建一個檔案，檔名 `啟動 MuseBridge.bat`，內容如下（用記事本貼上後存檔；存檔編碼選「UTF-8（無 BOM）」，換行用 CRLF，才不會在中文 Windows 上亂碼。**不要存成含 BOM 的 UTF-8**：Windows 記事本的 UTF-8 預設含 BOM，含 BOM 時 `cmd.exe` 會在第一行 `@echo off` 報錯；如果記事本沒有無 BOM 的選項，改用 VS Code／Notepad++ 存檔（選 UTF-8 無 BOM），或請 Muse 幫你寫檔）：

```bat
@echo off
chcp 65001 >nul
setlocal
title 啟動 MuseBridge（手動備援）
echo ============================================
echo  MuseBridge 手動備援啟動檔
echo  平常不需要點這個：開機後 Tray 會自己啟動。
echo  只有 Tray 圖示不見、又想手動啟動時才用它。
echo ============================================
echo.
rem --- 1. 叫起 Tray（優先用排程任務，失敗才直接啟動 exe）---
schtasks /run /tn "MuseBridge-Login" >nul 2>&1
if errorlevel 1 (
    echo 排程任務啟動失敗，改直接啟動 Tray ...
    powershell -NoProfile -Command "Start-Process 'C:\MuseBridge\MuseBridgeTray.exe' -Verb RunAs"
) else (
    echo 已叫起 Tray（MuseBridge-Login）。
)
echo.
rem --- 2. 等 Tailscale 連線（只看 Self.Online；找 tailscale 時先查 PATH，找不到才用預設安裝路徑）---
echo 等待 Tailscale 連線中...
set /a TS_TRIES=0
:ts_wait
powershell -NoProfile -Command "$c = Get-Command tailscale -ErrorAction SilentlyContinue; $e = if ($c) { $c.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' }; if ($e -and ((& $e status --json | ConvertFrom-Json).Self.Online -eq $true)) { exit 0 } else { exit 1 }" >nul 2>&1
if not errorlevel 1 goto ts_ok
set /a TS_TRIES+=1
if %TS_TRIES% GEQ 20 (
    echo [警告] 等了一段時間 Tailscale 仍未連線，請檢查網路或手動開啟 Tailscale。
    goto jupyter_wait
)
timeout /t 3 /nobreak >nul
goto ts_wait
:ts_ok
echo Tailscale 已連線。
echo.
rem --- 3. 取得 Tailscale IPv4 並等 Jupyter 就緒（Jupyter 只綁 Tailscale IP，不綁 127.0.0.1）---
:jupyter_wait
set "TS_IP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$c = Get-Command tailscale -ErrorAction SilentlyContinue; $e = if ($c) { $c.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' } else { $null }; if ($e) { $ip = & $e ip -4 2>$null | Select-Object -First 1; if ($ip) { $ip.Trim() } }" 2^>nul`) do set "TS_IP=%%i"
if "%TS_IP%"=="" (
    echo [錯誤] 拿不到 Tailscale IP：Tailscale 可能還沒連上，或剛才第 2 步就沒等到它。
    echo 請先確認 Tailscale 顯示 Connected，再重跑這個檔案。Jupyter 只綁 Tailscale IP，不綁 127.0.0.1，退回 127.0.0.1 是等不到東西的。
    pause
    exit /b 1
)
echo 等待 Jupyter 就緒中（http://%TS_IP%:8888）...
set /a J_TRIES=0
:j_wait
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -Uri http://%TS_IP%:8888/login -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto j_ok
set /a J_TRIES+=1
if %J_TRIES% GEQ 30 (
    echo [警告] 等了一段時間 Jupyter 仍未就緒，請看右下角圖示狀態與紀錄：
    echo   C:\MuseBridge\tray.log
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
goto j_wait
:j_ok
echo Jupyter 已就緒。
echo.
rem --- 4. 開啟瀏覽器 ---
echo 正在開啟 JupyterLab...
start "" "http://%TS_IP%:8888/lab"
echo 完成。此視窗可關閉。
timeout /t 3 /nobreak >nul
endlocal
```

另外，如果以前裝過舊版，Startup 資料夾裡可能還留著舊的開機自啟動捷徑（舊版開機跑黑窗 bat 的做法已廢除），把它刪掉：

```powershell
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\MuseBridge.lnk" -Force -ErrorAction SilentlyContinue
```

（沒有這個檔案時上面那句不會報錯，直接跳過。）

### (b) 成功的樣子

桌面出現 `啟動 MuseBridge.bat`。**這個檔只是手動備援，平常不需要點**：開機後 Tray 會自己啟動。只有 Tray 圖示不見、又想手動啟動時才點它。**絕對不要把它放進 Startup 資料夾**，否則開機會多跑一個黑窗。

### (c) 常見失敗與修法

- **雙擊 bat 後出現亂碼，或第一行就報錯（`@echo off` 附近）：** 存檔編碼或換行不對。用記事本重新存一次，編碼選「UTF-8（無 BOM）」，確定是 CRLF 換行。含 BOM 的 UTF-8 會讓 `cmd.exe` 在第一行就報錯；記事本沒有無 BOM 的選項時，改用 VS Code／Notepad++ 存檔，或請 Muse 幫你寫檔。
- **bat 說 Tailscale 一直未連線：** 先看第 2 步：Tailscale 是否已登入、是否顯示 Connected。Tailscale 沒連上，bat 會等一段時間後跳過，Jupyter 那段還是會繼續等。
- **bat 說「拿不到 Tailscale IP」就停住了：** Tailscale 還沒連上（或剛才第 2 步就沒等到它）。先確認 Tailscale 顯示 Connected，再重跑這個檔案；不要把 IP 改成 `127.0.0.1`，Jupyter 不綁那個位址，改了也等不到。
- **bat 說 Jupyter 一直未就緒：** 看右下角 Tray 圖示狀態與 `C:\MuseBridge\tray.log`；通常是第 4 步密碼沒設好、第 5 步 exe 不在、或第 6 步排程沒建好。回到對應的步驟檢查，不要只重跑 bat。

### (d) 失敗後重跑

修好後重跑**第 8 步**（重新存檔即可）。桌面檔案就位才能做第 9 步。

---

## 第 9 步：填寫 `config.json`，把密碼交給 Muse

### (a) 指令

在電腦上這份 repo 的 `jupyter` 資料夾裡，把 `config.example.json` 複製一份改名為 `config.json`（不要直接改 `config.example.json` 本身），再填入你自己的值（電腦上這份 `config.json` 供第 10 步 `check-all.ps1` 驗證本機登入，Muse 的工作區也會有一份指向 Muse 端密碼檔路徑的 `config.json`）：

```powershell
Copy-Item jupyter\config.example.json jupyter\config.json
```

（在 repo 根目錄執行。）然後用文字編輯器打開 `jupyter\config.json`，填寫：

```json
{
  "host": "<tailscale-ip>",
  "password_file": "<password-file-path>",
  "ports": [8888, 8889]
}
```

- `host`：填第 2 步記下的 Tailscale IP（`100.x.x.x`），不要留佔位符 `<tailscale-ip>`。
- `password_file`：填密碼檔的完整路徑（見下方密碼交接；電腦上跑第 10 步時填你電腦上的 `jupyter-password.txt` 路徑，Muse 那邊則填 Muse 工作區裡的 `jupyter-password.txt` 路徑）。`config.json` 只寫路徑，不寫密碼本身。**電腦上的密碼檔要放好**：放在只有你能看到的地方（例如 `C:\MuseBridge\jupyter-password.txt`，或任何只有你能存取的資料夾），不要放桌面、不要放 OneDrive／Dropbox 這類會同步或共享的資料夾。第 10 步的 `check-all.ps1` 要用電腦上這份密碼檔登入驗證，所以驗收通過之前不要刪它；驗收通過後想清掉也可以，但之後再跑 `check-all.ps1` 會因為找不到密碼檔而在 Jupyter 段失敗——到時再從第 4 步的密碼重新建一個密碼檔、改 `config.json` 的路徑就好。
- `ports`：照抄 `[8888, 8889]`。

### (b) 成功的樣子

`jupyter\config.json` 存在，且 `host` 是你的真實 Tailscale IP、`password_file` 指向一個真實存在的密碼檔，兩個欄位都不是 `<...>` 佔位符。**`config.json` 絕對不要提交進 repo**（裡面有你的 IP 與密碼檔路徑）。

### (c) 密碼交接（不要跳步）

Jupyter 密碼**絕對不要直接貼在對話裡**。正確的交接方式只有一種：走文字檔（完整 7 個步驟與 [README.md](../README.md)「密碼交接」一節一致，請照編號走，不要跳步）：

1. **密碼是誰設的：** 第 4 步你自己在電腦上設的密碼（輸入時不會顯示字元，輸入兩次），只存在你的電腦上，不會印出來，也不會寫進任何檔案。
2. **你另外建一個密碼檔：** 在自己的電腦上新建一個純文字檔，檔名叫 `jupyter-password.txt`，內容**只有那組密碼一行字**，不要多寫別的東西。
3. **用附件上傳給 Muse：** 用 Muse 的檔案上傳功能，把 `jupyter-password.txt` 當附件傳給自己的 Muse。**不要把密碼打字貼在對話框裡**，也不要截圖密碼。
4. **Muse 收到後這樣存：** Muse 把它存在自己的工作區裡（例如與 `jupyter/config.json` 同一層的 `jupyter-password.txt`），並把完整路徑寫進 `jupyter/config.json` 的 `password_file` 欄位。
5. **Muse 之後怎麼用：** Muse 每次連線登入時都去讀 `password_file` 指定的檔案，**絕對不要把密碼貼回對話裡**，也不要寫進 repo、log 或任何要提交的檔案。
6. **忘記密碼或要換密碼：** 照安裝第 4 步再設一次新密碼，再照本節第 2–4 點重新建檔、上傳、更新 `config.json` 的路徑（若檔名或路徑沒變，路徑不用改）。
7. **要刪除密碼檔：** 在 Muse 的工作區裡把 `jupyter-password.txt` 刪掉，並把 `jupyter/config.json` 的 `password_file` 欄位清空或改成新的檔案路徑；同時也要在電腦上重設 Jupyter 密碼（見本節第 6 點／安裝第 4 步），舊密碼才真正失效——只刪檔案不換密碼，舊密碼還是能登入。

### (d) 失敗後重跑

修好後重跑**第 9 步**。`config.json` 填好、密碼檔已交給 Muse，才能做第 10 步。

---

## 第 10 步：執行 `scripts/check-all` 驗收

### (a) 指令

先叫起 Tray（如果右下角還沒有出現綠色的 MuseBridge 圖示），在 PowerShell 貼上：

```powershell
schtasks /run /tn "MuseBridge-Login"
```

等幾秒鐘看到右下角 Tray 圖示變成**綠色**後，在 repo 根目錄的 PowerShell 貼上：

```powershell
powershell -ExecutionPolicy Bypass -NoProfile -File scripts\check-all.ps1
```

它會依序檢查五段：Tailscale → Jupyter 登入 → Tray（程序、排程與 -Settings、防火牆、venv 執行檔、Tray 檔案、看門狗心跳）→ kernel 數量 → agy CLI。每一段印出 PASS / FAIL / SKIP，最後印出 Summary。

### (b) 成功的樣子

最後印出：

```text
Result: PASS - all segments ok.
```

五段全部 PASS 才算裝好。**任何一段 FAIL，安裝就不算完成**，即使其他段都通過。

### (c) 常見失敗與修法

- **`Config not found` 或 `host` / `password_file` 還是佔位符：** 回到第 9 步：`jupyter\config.json` 沒建好或沒填完。
- **Tailscale 段 FAIL：** 回到第 2 步（Tailscale 沒連上）或第 7 步（防火牆擋掉）。
- **Jupyter 段 FAIL：** 回到第 4 步（密碼或雜湊位置）或第 3 步（JupyterLab 沒裝好）。
- **Tray 段 FAIL：** 回到第 5 步（exe 不在 `C:\MuseBridge\`）、第 6 步（排程缺了或 Tray 沒起來）或第 7 步（防火牆規則缺了），看 FAIL 訊息寫的是哪一項。
- **某段 SKIP：** 在 Windows 電腦上跑 `check-all.ps1` 時，若 `Jupyter` 段失敗，則 `Kernels` 段會印 `SKIP`（跳過）；若在非 Windows 機器跑 `check-all.py`，`Tailscale`、`Tray` 與 `agy CLI` 三段都會印 `SKIP`。SKIP 不算 FAIL，但 Summary 會註明「PASS (with skipped segment(s))」——代表不是每一段都驗過，缺的那段要另外確認。
- **`agy CLI` 段 FAIL：** 電腦的 PATH 找不到 `agy` 指令或 `agy --help` 失敗。請先照前置條件「安裝 Antigravity CLI（agy）」裝好（`irm https://antigravity.google/cli/install.ps1 | iex`，再跑 `agy --version` 確認）；若是之後派工時才說登入過期，在電腦上重新互動登入一次 agy 再重派（見 [docs/call-agy.md](call-agy.md)）。
- **kernel 數量超過上限（`Kernels` 段 FAIL）：** 預設超過 10 個 kernel 時會報 **FAIL**（並印出清理指令）。請先用 `--dry-run` 預覽，確認長任務都已改走 WMI 後，再執行 `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` 清理（若電腦上只有 `py` 能用，把 `python` 換成 `py`；詳見 `docs/jupyter.md`）。

### (d) 失敗後重跑

修好失敗的那一段對應的步驟後，重跑**第 10 步**。直到 `Result: PASS` 才算完成。

---

## 驗收完成後的樣子

- 右下角出現圓形 Tray 圖示，圖示變成**綠色**（綠＝Jupyter 運行中且 Tailscale 已連線）。
- 點兩下 Tray 圖示可開啟 JupyterLab。
- 把 Tailscale IP（第 2 步記下的 `100.x.x.x`）與 port `8888` 告訴你的 Muse，Muse 就能用第 9 步的 `config.json` 連進來。
- 重開機後 Tray 會自己起來（MuseBridge-Boot 登入前 headless 啟動，MuseBridge-Login 登入後 30 秒啟動 UI），不需要點第 8 步的桌面 bat。

---

## 移除 (uninstall)

要完整移除 MuseBridge 時，照以下順序做。**全部都要用系統管理員 PowerShell。**

### 一定會刪的：三個排程、三條防火牆規則

先刪三個排程，再停 Tray、刪防火牆規則。**順序不能反過來**：先停 Tray 的話，看門狗會在 1 分鐘內把它拉回來，之後的刪除就白做了。

```powershell
schtasks /delete /tn "MuseBridge-Login" /f
schtasks /delete /tn "MuseBridge-Boot" /f
schtasks /delete /tn "MuseBridge-Watchdog" /f

Get-Process -Name "MuseBridgeTray" -ErrorAction SilentlyContinue | Stop-Process -Force

Remove-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -ErrorAction SilentlyContinue
```

刪完驗證：

```powershell
schtasks /query /tn MuseBridge-Login
schtasks /query /tn MuseBridge-Boot
schtasks /query /tn MuseBridge-Watchdog
Get-NetFirewallRule -DisplayName "MuseBridge-*"
```

排程的三個查詢都要報「找不到」（查不到就是刪掉了），防火牆查詢應該印不出任何規則。

### 問過使用者再刪的：資料

刪排程與防火牆規則之後，**先問使用者要不要同時刪除資料**，等他回答再動手：

- `C:\MuseBridge`（Tray 執行檔、設定檔、log）
- `C:\jupyter-env`（虛擬環境與 JupyterLab）
- 桌面的 `啟動 MuseBridge.bat`

使用者說「刪」才執行：

```powershell
Remove-Item C:\MuseBridge -Recurse -Force
Remove-Item C:\jupyter-env -Recurse -Force
Remove-Item (Join-Path ([Environment]::GetFolderPath("Desktop")) "啟動 MuseBridge.bat") -Force -ErrorAction SilentlyContinue
```

使用者說「不刪」，就只移除程式、排程與防火牆規則，保留上面這些資料，之後想重裝時第 3 步會偵測到已存在的虛擬環境、第 5 步會覆寫 Tray。

---

## 自我檢查／驗收（給 Muse 看的）

- [ ] 第 1–10 步全部跑完，每一步的 (b) 驗證都通過。
- [ ] 第 10 步 `scripts/check-all.ps1` 印出 `Result: PASS - all segments ok.`。
- [ ] Tray 圖示綠色，點兩下能開 JupyterLab。
- [ ] Tailscale 兩台裝置的金鑰都已設為永久（見 [docs/tailscale.md](tailscale.md)，管理後台顯示 Key expiry disabled）。
- [ ] `jupyter\config.json` 不在待提交清單裡（裡面有你的 IP 與密碼檔路徑）。
