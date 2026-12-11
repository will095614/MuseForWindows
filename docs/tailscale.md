# Tailscale

本文件說明 Tailscale 的安裝、設定、測通方式與防火牆規則。本專案的 Tailscale 只用來連到本機電腦的 Jupyter。

## 前置條件／輸入

- Windows 電腦已安裝 Tailscale（若尚未安裝，照 `docs/install-steps.md` 第 2 步手動安裝）。
- 你的 Windows 電腦在 Tailscale 上的 IP（佔位符 `<tailscale-ip>`），填在本機設定檔，不進 repo。
- **還沒有 Tailscale 帳號的話，先註冊一個免費帳號**：到 `https://login.tailscale.com/` 註冊，註冊完再下載安裝，不要先裝了才發現沒帳號可登。

## 步驟／規則／輸出

### 安裝與設定

- 以 `--unattended=true` 方式設定 Tailscale，讓它在無人值守下保持連線。
- Tailscale 的用途只有一個：連到本機電腦的 Jupyter，不做其他用途。
- 查自己的 Tailscale IP：按 `Win + R`，輸入 `cmd`，按 Enter 打開命令提示字元；輸入 `tailscale ip -4`，按 Enter，顯示的那組 `100.x.x.x` 就是你的 Tailscale IP。

### 把兩台裝置的金鑰設為永久（Muse 自己去改）

- Tailscale 裝置的金鑰預設 180 天過期，過期那天隧道會無聲無息斷掉，Muse 再也連不上你的電腦。裝好 Tailscale 後一定要把這一步做掉，不然半年後會莫名其妙斷線。
- 這一步不用你自己動手：跟你的 Muse 說「幫我把 Tailscale 兩台裝置的金鑰改成永久」，Muse 會自己開雲端瀏覽器到 Tailscale 管理後台（`https://login.tailscale.com/admin/machines`），登入你的 Tailscale 帳號，逐台把金鑰過期關掉（Disable key expiry）。
- 兩台裝置都要改：(1) 你的 Windows 電腦；(2) 你的 Muse 所在的虛擬機（Muse 的 Tailscale 節點）。只改一台，另一台到期還是會斷。
- 驗收：管理後台裡兩台裝置都顯示金鑰不過期（Key expiry disabled）。

### 測通方式（重要：直接測會得到假訊號）

- **直接 curl／ping tailnet IP 一律失敗，這是假訊號，不代表不通。** 不要憑這個結果判斷連線斷了。
- **唯一的連通測試是用 `jupyter/driver.py` 登入看看。** driver 登入成功就是通了；登入失敗就依 `fix-bridge` 的檢查順序（Tailscale → Jupyter → Tray → kernel 數）定位斷點。
- 補充說明「執行環境的 proxy」是什麼意思：`driver.py` 會讀執行環境的 `HTTPS_PROXY` 環境變數；只有當 proxy 主機名稱是已知的執行環境 egress proxy（`hatch-egress-proxy`）時，才會把連接埠改成 `3130`，其他自訂 proxy 一律原樣使用（見 `driver.py` 的 `_proxy_url`）。如果你是在自己的環境直接跑 driver、沒有設 `HTTPS_PROXY`，連線就直接走，不經 proxy。**proxy 只是 driver 內部的連線方式，不是另一種測試**——不要拿 proxy 測通與否當作判斷標準，driver 登入才是驗收。
- 若 driver 登入失敗，先確認 Tailscale 圖示顯示 Connected、IP 沒有變，再往 Jupyter 那一段查。

### 防火牆規則

照 `docs/install-steps.md` 第 7 步建立三條系統防火牆規則，開放 port 8888，僅允許 Tailnet 範圍：

| 規則 | 用途 |
|---|---|
| `MuseBridge-Allow-Tailnet` | 允許 Tailnet 範圍（`100.64.0.0/10` 與本機 `127.0.0.1`）存取 port 8888 |
| `MuseBridge-Block-LAN` | 擋私人區網網段（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`）存取 port 8888 |
| `MuseBridge-Block-Public` | 擋公用網路（Public）設定檔存取 port 8888 |

規則名、連接埠、允許範圍都是固定的，由第 7 步建立，不要手動改。

**防火牆跳出詢問時，只勾私人網路（Private），絕對不要勾公用網路（Public）。** Jupyter 只需要給 Tailscale（私人網路）放行；勾了公用網路會把 port 8888 對外暴露，沒必要也不安全。因為第 7 步已建好系統防火牆規則，通常不會再跳這個詢問。

### 任務做到一半隧道斷了怎麼辦

如果 Muse 正在你電腦上跑任務時 Tailscale 隧道斷了（例如電腦睡著、網路斷線、Tailscale 自己掉線），請照這個順序處理，不要急著重跑任務：

1. **等一等**：先等 Tailscale 恢復 Connected（筆電喚醒後、網路回來後，Tailscale 通常會自己重連）。
2. **重新檢查**：用 `jupyter/driver.py` 登入確認通道回來了。
3. **先讀狀態檔，再決定要不要重跑**：如果當時有長任務在跑，先讀它的狀態檔（WMI 長任務的狀態檔，見 `run-muse-local` skill），看任務是還在跑、已經跑完，還是真的不見了。
4. **只有任務真的不見了才重新派**：狀態檔顯示任務還在跑或已完成，就不要重派（重派會重複執行）；只有狀態檔讀不到、或明確顯示任務已消失，才重新派工。

### 注意事項

- 電腦關機或 Tailscale 斷線，隧道就斷了，Jupyter 也就連不上了；先檢查電腦開機與 Tailscale 連線狀態。
- 睡著／斷線後隧道會斷，醒來或重連後要等 Tailscale 恢復再連 Jupyter。
- **筆電闔上或進入睡眠時，隧道一定會斷**，Muse 在那段時間連不進來；喚醒後等 Tailscale 顯示 Connected，再請 Muse 繼續工作。
- **Tailscale IP 變了怎麼辦**：重開機後 IP 通常不變，但換了網路時可能變。恢復方法：用 `tailscale ip -4` 查新的 IP，告訴你的 Muse；再把 `jupyter/config.json` 裡的 `host` 改成新的 IP，然後重跑一次 `scripts/check-all` 確認全通。

## 自我檢查／驗收

- Tailscale 已設定 `--unattended=true`，且狀態為連線中。
- 兩台裝置（Windows 電腦＋Muse 虛擬機）的金鑰都已設為永久（管理後台顯示 Key expiry disabled）。
- 用 `jupyter/driver.py` 登入測通成功（直接 curl／ping 失敗不算失敗，是已知假訊號）。
- 三條防火牆規則已建立（`MuseBridge-Allow-Tailnet`、`MuseBridge-Block-LAN`、`MuseBridge-Block-Public`），port 8888 僅對 Tailnet 範圍（`100.64.0.0/10` 與本機）開放，且 Jupyter 只綁在 Tailscale IP 上。
- 斷線排查時能按順序定位：先看電腦開機與 Tailscale 狀態，再看 Jupyter。
- 任務中途隧道斷了，知道先等、再測、讀狀態檔，任務真的不見了才重派。
