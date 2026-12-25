# Security Policy

> **Covers:** whether this project still gets fixes, how to report a problem, what to do if a password leaks, and what must never be committed.
> **Does not cover:** deliberate design choices ([docs/design.md](docs/design.md)).
> **Read when:** committing changes, or reporting a security problem.

## This project no longer gets updates

This is the final version of MuseForWindows, and the repository is being archived (read-only). An install you already have can keep running, but **no security fixes will be published here**, even for problems found later. Jupyter, Python, and Tailscale are separate programs, so keep updating those yourself.

For a version that is still maintained, use [MuseUnleashed](https://github.com/will095614/MuseUnleashed).

## What must never be committed to the repo

Never commit any of the following to version control. If you spot any of them in the repo, notify the maintainer immediately. Deleting the latest commit does not remove a secret from git history: first revoke/rotate the exposed secret, then let the maintainer decide on history cleanup.

- Passwords (Jupyter password or any account password)
- Tokens (Tailscale, Jupyter, GitHub, or any other service token)
- API keys (for any service)
- Private keys and certificates (`.pem`, `.key`, `.pfx`, etc.)
- Personal information: Tailscale IPs, personal usernames/accounts other than your GitHub username, email addresses (except the public security contact address: the maintainer contact email in the "Reporting a security vulnerability" section below is intentionally public), Windows usernames, and personal paths

Keep only placeholders in the repo: `<tailscale-ip>`, `<github-username>`, and `<workspace-path>`. Put the real values in local config files on your own PC and never share them.

`.gitignore` blocks several common secret and local files: `.env`, password files whose names contain `password` or `passwd`, status flag files (`*.flag`), log files (`*.log`), token files whose names contain `token`, `jupyter/config.json`, `models.md`, and `RunLocalMuse.bat`. However, it is **not foolproof**: password files without `password`, `passwd`, or `token` in their names, `config.json` files outside `jupyter/`, and other secret files with custom names are not caught by `.gitignore`. **Always inspect `git status` before committing** to confirm no secrets are staged or untracked; do not assume `.gitignore` covers everything.

## Recommended security practices

- Do not upload files containing API keys.
- Enable GitHub two-factor authentication (2FA).
- The command log on your PC (`muse-commands.log`) hides passwords only when it recognises them. Look through it before sharing it with anyone.
- Never paste your Jupyter password into chat or anywhere public.

## Reporting a security vulnerability

Reports are still welcome, for example about a password, token, or API key that was committed by accident. Do not expect a fix in this repository.

**Send an email to will095614@gmail.com.** Say what the problem is and where it is: the commit, file, and line. GitHub's private form (`Security` tab, then `Report a vulnerability`) also works if it is shown, but it may not be available once the repository is archived.

- Never put the secret itself in the report, or in a public issue, discussion, or social media post.
- If the secret is yours, revoke or change it first. Do not touch anyone else's.
- If the problem is also in MuseUnleashed, say so, because it can be fixed there.

## If your Jupyter password may have leaked

1. Change it (install [Step 4](docs/install-steps.md#step-4-set-the-jupyter-login-password)).
2. Restart Jupyter from the Tray icon, so old sessions end.
3. Pair Muse again, so both copies of the password file are replaced.
4. Check which people and devices on your Tailscale network could reach this PC.
