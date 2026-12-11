# Call Agy — 派 agy 寫程式

## 什麼時候用這個 skill

Muse 自己經 local Jupyter 直接做不了的難 coding，才派給 agy（Antigravity CLI），例如「派 agy 寫這個」、「叫 agy 改掉這個問題」。這個 skill 只負責派工與驗收，不寫程式本身。**本機小任務（寫小程式、跑指令、讀寫檔案）走 `run-muse-local` 直接做，不要用這個 skill。**

## 輸入

- 目標工作區路徑（`<工作區路徑>`）與要執行的任務／修改需求。
- 模型／檔位（使用者當次已直接指定就不用問；沒指定時，派工前問使用者，並直接列出檔位選項讓他選）。
- agy 已安裝在 Windows 電腦上且已登入過一次（安裝做法見 `docs/install-steps.md` 前置條件；沒裝就不要派，先請使用者裝好、`agy --version` 有反應才派）。

## 派工前先問：問模型／檔位，直接列出選項

- 派工前問使用者要用哪個模型／檔位，**並直接列出選項**（不要只問一句「要用哪個模型」就等他答）。**使用者當次已經直接指定了就不用問。**
- 選項（以 `agy models` 當下列表為準；檔位就是模型 ID 本身）：Orchestrator Neon（`gemini-pro-orchestrator-neon`，無檔位、不接受 `--effort`）、Gemini 4 Neon 低／中／高／xhigh（`gemini-4-neon-low`／`gemini-4-neon-medium`／`gemini-4-neon-high`／`gemini-4-neon-xhigh`）、Gemini 4 Hydrogen 低／中／高／xhigh、Gemini 4 Carbon 低／中／高。**注意：要 xhigh 就直接選 `gemini-4-neon-xhigh`，不要加 `--effort xhigh`（實測會報錯說衝突）。**
- 要先講清楚：`--effort` 不能加在有檔位的模型 ID 上，也不能加在 orchestrator 模型上；**不要把網頁版 Gemini 的三檔（低／中／高）抄過來當 agy 的選項**，兩個平台的檔位不一樣。
- 沒有使用者選定，就不派。

## 派工前先等：完整清單

- 逐項彙整要改的問題／要做的事，列成清單給使用者看。
- **等使用者確認完整清單，才發送。**使用者還沒說完就不要派。
- 每次派工約 1.6 萬 input tokens 固定開銷，適合批次任務，不要為了一句話派一次。

## 派工流程（強制，不可跳步）

1. 把這次任務的完整 prompt 寫成 prompt file（例如 `_prompt.md`），放在工作區路徑下。prompt 內容每次都不一樣，沒法預寫。
   - 寫完先確認檔案真的存在、大小不是 0（例如看 `Get-Item` 的 Length 大於 0），再派工。檔案不存在或大小是 0 就不要派，先修好檔案。
2. 用短單行 `-p` 叫 agy 讀檔，例如：
   `-p 'Read _prompt.md in <工作區路徑> and follow it exactly.'`
   - multiline prompt 當 `-p` 參數會壞（exit 2），stdin 也不行，不要試。
   - CLI 與 IDE 對話儲存分開，`--conversation <IDE id>` 回 `not_found`；要給 IDE agent 的指令只能由使用者自己貼上，不要用 `-p` 冒充。
3. 派工前先清掉舊的 EXIT 狀態檔（刪除，或改名備份），再經 WMI 起 PowerShell wrapper 跑 agy，wrapper 寫 EXIT 狀態檔回報。
   - 舊的 EXIT 檔不先清掉，驗收時會把上次殘留的 RC=0 誤認成這次的結果。清掉後再起 wrapper，EXIT 檔不存在才是正確的起點。
   - **一律用隱藏視窗（`-WindowStyle Hidden`）**：可見的 PowerShell 視窗若被關掉，整個派工隨之中斷、log 寫不出來。
   - 起好後先確認 wrapper 的 PID 真的存在（例如 `Get-Process -Id <PID>` 查得到），再開始等。WMI 回了 PID 但行程不存在，就是起失敗，不要去等一個不會出現的 EXIT 檔。
   - EXIT 檔規格：檔名 `EXIT-<任務>.txt`（任務名自取，每次派工用不同名字），內容第一行 `RC=<數字>`（0 是成功）、第二行 ISO-8601 完成時間。wrapper 範本與完整規格見 `docs/call-agy.md`「WMI wrapper 與 EXIT 檔規格」一節。也可以直接用 repo 內建的 `jupyter/wmi-run.ps1` 起 agy，驗收改讀它寫的 `wmi-task-status.json` 裡的 `exit_code`；兩種寫法只能選一種，不要混著驗。
4. 輪詢等 EXIT 檔出現，**硬上限 60 分鐘**。超過 60 分鐘還沒有 EXIT 檔，就視為卡住，走下面的終止流程，不要無限等下去。
5. 讀 EXIT 檔驗收：看 RC 是不是 0、看完成時間。
6. 回報時要附證據：PID、commit（若有提交）、產出檔案大小（bytes）。沒有證據就不說做完了。

## agy 憑證過期了怎麼辦

agy 的登入憑證存在 Windows 電腦上的快取，過期後派工會失敗（例如回報登入過期、憑證失效、要重新驗證）。恢復方法：請使用者在他的 Windows 電腦上重新互動登入一次 agy（打開 agy 完成一次登入），登入留在 agy 裡面，Muse 不會替他登入；登入完成後，再重跑一次派工流程。注意：CLI 與 IDE 的對話是分開儲存的，重新登入不會把 CLI 派工改派到 IDE 對話。

## 卡住時的終止流程（kill path）

- 超過 60 分鐘還沒有 EXIT 檔，或 wrapper PID 還在但 log 很久沒動，就判定卡住：
  1. 先用 PID 終止 wrapper：`Stop-Process -Id <PID> -Force`（或 `taskkill /PID <PID> /F`），再確認 PID 已經消失。
  2. 回報失敗：附上已跑的時間、log 尾巴、PID 已終止的確認。卡住的派工不要說成成功。
  3. 不要在沒確認舊 wrapper 已死的情況下重派一次，否則兩個 agy 會同時跑。重派前一樣先清掉舊的 EXIT 檔。

## 驗收

- EXIT 檔存在、RC=0、回報裡有 PID／commit（若有提交）／bytes 證據，才算派工完成。
- 驗收前要確認這個 EXIT 檔是這次派工寫的：派工前已經清掉舊檔，看到的 EXIT 檔只能是這次的。
- RC 不是 0、沒有 EXIT 檔、log 是空的，就報失敗並貼 log 尾巴，不要硬說成功。
