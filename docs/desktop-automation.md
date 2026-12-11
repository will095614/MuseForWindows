# 桌面自動化（desktop-automation）

> **實驗性（experimental）：本文件內容未部署、未實測，不列入首版安裝範圍。** 以下寫的是評估中的方向，不是已完成的功能，請勿當作安裝指南使用。

## 前置條件／輸入

- 了解本文件是評估記錄，不是操作手冊。
- 評估對象：Cua Driver 與 Vercel Labs agent-desktop，兩者擇一評估中，尚未決定安裝哪一個。
- 目標構想：Muse 操控本地 Antigravity 操作 Cua Driver，另由 Muse 操控網頁版 Gemini 讀截圖、回內容與座標，再交回 Antigravity 執行；看圖燒網頁版額度，agy Pro 池只花在判斷與執行。

## 步驟／規則／輸出

### Cua Driver：已查到的官方路徑（未部署）

1. 用 PowerShell 安裝腳本安裝 Cua Driver。
2. 執行 `cua-driver mcp-config --client antigravity`。
3. 合併進 `%USERPROFILE%\.gemini\config\mcp_config.json`，**合併前先備份原檔**。

以上步驟僅為查到的官方路徑，尚未在實機上部署或驗證。

### agent-desktop：評估中

- Vercel Labs agent-desktop 評估中，尚未決定是否採用。
- 在決定之前，不安裝、不寫入正式安裝流程。

### 半手動迴圈構想（未實測）

- 網頁版 Gemini 讀截圖回內容與座標，agy 只做判斷與執行。
- 這個迴圈是半手動的，且未實測，不列入首版。

### 首版範圍

- 桌面自動化**不列入首版**：未部署、未實測，寫進首版會誤導。
- 首版範圍只有本地 Jupyter 這條線（見 README）。

## 自我檢查／驗收

- 能說出本文件是實驗性評估，不屬於首版。
- 沒有把 Cua Driver 或 agent-desktop 當作已安裝、已驗證的功能來使用或向他人介紹。
- 若未來要部署，必須先實測通過，再把本文件改寫為正式操作文件，並通過驗收後才列入發版範圍。
