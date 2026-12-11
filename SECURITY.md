# 安全政策（SECURITY.md）

## 絕對不要放進 repo 的東西

以下內容一律不進版控，發現了請立即移除並通知維護者：

- 密碼（Jupyter 密碼、任何帳號密碼）
- Token（Tailscale、Jupyter、GitHub 或其他服務的 token）
- API key（任何服務的 API key）
- 私鑰、憑證（`.pem`、`.key`、`.pfx` 等）
- 個人資訊：Tailscale IP、GitHub 帳號以外的個人帳號、電子郵件、Windows 使用者名稱、個人路徑

repo 裡只留佔位符：`<tailscale-ip>`、`<GitHub 帳號>`、`<工作區路徑>`。真正的值填在本機設定檔裡，留在各自電腦上，不共用。

`.gitignore` 擋住了以下幾種常見的機密檔：`.env`、檔名含 `password`／`passwd` 的密碼檔、狀態旗標檔（`*.flag`）、log 檔（`*.log`）、檔名含 `token` 的 token 檔，以及 `jupyter/config.json`。但它**不是萬能的**：檔名沒有 `password`／`passwd`／`token` 字樣的密碼檔、放在 `jupyter/` 以外的 `config.json`、以及其他你自己取名的機密檔，`.gitignore` 都擋不住。**提交前一定要親眼檢查 `git status` 的待提交清單**，確認沒有機密混進去，不要只憑「`.gitignore` 已涵蓋」就放心。

## 建議的安全習慣

- 不要上傳含有 API key 的檔案。
- 建議開啟 GitHub 雙重驗證（2FA）。
- Jupyter 密碼走文字檔交接，不貼在對話或任何公開地方。

## 回報安全問題

如果你發現本專案有安全問題（例如 repo 裡不小心出現了密碼、token 或 API key，或有其他安全漏洞），請不要公開發 issue。

**請用 GitHub 的私人漏洞回報（Private vulnerability reporting）回報：** 到 repo 頁面 → `Security` 分頁 → `Report a vulnerability`，照表單填寫問題內容與位置。只有維護者看得到這份回報，不會公開。

發版前，維護者請先到 repo 的 `Settings` → `Security` 確認已開啟 Private vulnerability reporting；如果尚未開啟，開了才能用上面這個管道。

如果私人漏洞回報無法使用（例如你沒有 GitHub 帳號），請直接聯繫 repo 維護者（聯繫方式：will095614@gmail.com，或透過 GitHub 帳號 will095614），說明問題內容與位置。

回報時請注意：

1. 不要在公開 issue、公開討論區或社群媒體上貼出機密內容本身。
2. 若你不小心把機密推上來了，請立即通知維護者，並依指示撤銷、輪替相關的密碼、token 或 key（只撤銷你自己的，不要動別人的）。

維護者收到回報後會盡快確認與處理。
