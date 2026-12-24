# Security Policy

> **Covers:** what must never be committed, how to report a problem, and what to do if a password leaks.
> **Does not cover:** deliberate design choices ([docs/design.md](docs/design.md)).
> **Read when:** committing changes, or reporting a security problem.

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

If you discover a security issue in this project (for example, a password, token, or API key accidentally committed to the repo, or another vulnerability), please do not open a public issue.

**Use GitHub Private vulnerability reporting:** Go to the repository page → `Security` tab → `Report a vulnerability`, and fill out the form describing the issue and its location. Only the maintainer can see this report; it is not made public.

If private vulnerability reporting is unavailable (for example, if you do not have a GitHub account), contact the repo maintainer directly (via email at will095614@gmail.com, or via GitHub user will095614) and describe the issue and its location.

When reporting:

1. Never post the secret itself in a public issue, discussion, or on social media.
2. If you accidentally push a secret, notify the maintainer immediately and follow instructions to revoke and rotate the affected password, token, or key (only revoke your own; do not touch anyone else's).

The maintainer will acknowledge and address reports promptly.

## Scope and leaked Jupyter password

Only the latest `master` is supported. When reporting, include the commit, file, and line, but never the secret itself. If a Jupyter password may have leaked: change it (install Step 4), restart Tray/Jupyter so old sessions die, replace both password-file copies, and check who could reach the tailnet device.
