# MuseForWindows

> **If you are Muse,** start with [docs/muse-guide.md](docs/muse-guide.md).

*Unofficial, independent project. Not affiliated with, endorsed by, or sponsored by Meta Platforms, Inc.*

![Muse, on your Windows PC: ask from your phone, Muse does the work on your PC](docs/images/how-it-works.png)

*Phone status bar in the image above: "Every iPhone Status Bar / Indicator" by Anashkin Andrey (Figma Community), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*

## What is this?

Muse lives in the cloud and normally cannot touch your computer. MuseForWindows builds a private bridge to your Windows PC, so you can ask Muse from your phone, the web, or the desktop app, and it does the work on your PC.

- Find, read, write, and organise your files.
- Run commands and scripts, including long jobs that keep going while you are away.
- Work quietly in the background, with no windows popping up.
- Keep working after a restart, even before you sign in to Windows.
- Show you what it ran: every command is listed in a log on your PC.

![Architecture: Muse connects through Tailscale to JupyterLab on your Windows PC](docs/images/architecture.png)

Muse reaches your PC through [Tailscale](https://tailscale.com/), a private encrypted connection between your own devices. On the PC it uses JupyterLab, a well-known tool for running code. A small icon near the clock shows whether everything is working.

## Good to know first

Some choices here look unusual. Decide whether you are comfortable with them before you install.

- **You are giving Muse real access.** You choose how much, and can change it later:
  - **Full:** Muse works as administrator and can reach your whole `C:` drive.
  - **Sandbox:** Muse has no administrator rights and asks before deleting, installing, or changing settings. It is **not** a sealed box: code Muse runs can still read and change your own files.
- **Use it only on your own personal PC,** never on a work computer or someone else's.
- **Your Jupyter password is kept in a plain text file** on your PC, and you upload a copy to Muse once. Keep it private and never paste it in chat.
- **The connection does not expire.** Tailscale normally ends it after 180 days without telling you. Setup turns that off, so the bridge does not suddenly stop.
- **The icon program is not signed.** It is built on your PC from source code you can read here, so Windows may warn you about it.
- **Choosing Exit on the icon turns everything off,** including Tailscale for the whole PC. It asks you first.

Every deliberate choice, with its reason: [docs/design.md](docs/design.md).

## Getting started

![Getting started in three steps: paste the link and pick full or sandbox mode, follow the instructions, then use Muse like you always do](docs/images/getting-started.png)

You need a Windows 10 or 11 PC you can sit at, administrator access, a free Tailscale account, and about 20 to 30 minutes.

1. Paste this link to your Muse: `https://github.com/will095614/MuseForWindows`
2. Choose full or sandbox, and follow along. Muse gives you each command, and you paste it and see what it does.
3. Ask for something, such as "What is on my Desktop?"

Already installed? Paste the link again and ask Muse to update.

Prefer to follow it with pictures and explanations? Open [the tutorial](MuseBridge/MuseBridge-Tutorial.html) in your browser.

## Optional extras, all from Google

If you ask, Muse can also hand a task to **agy**, **web Gemini**, or **AI Studio**. You do not need any of them. They are all Google services because the author uses Google's plans; other providers are not supported yet and may be added over time. Muse never uses them unless you ask, and never spends money on its own.

## No longer updated

MuseForWindows no longer gets updates, **including security fixes**. An existing install keeps working. The project continues as [MuseUnleashed](https://github.com/will095614/MuseUnleashed), and new users should start there.

![MuseForWindows and MuseUnleashed compared](docs/images/comparison.png)

| | MuseForWindows (older) | MuseUnleashed |
|---|---|---|
| **Status** | No longer updated, no security fixes | Maintained |
| **Download** | Source code only | Unsigned `.exe` with checksums, or source |
| **Setup** | 10 manual steps guided by Muse | Setup wizard that can resume |
| **Pairing** | Upload a file containing your password | Match a 6-character code and approve on the PC |
| **Password** | You choose it | 36 random characters |
| **On your PC** | Tray menu and command log | Tray menu and 6-tab Companion App |
| **App languages** | English | English, Traditional and Simplified Chinese |
| **Command log** | Yes, about 10 MB | Yes, about 30 MB, can be cleared in the app |
| **Repair** | Script or `/fix-bridge` | **Check & Repair** tab |
| **Updates** | `/update-all`; Muse makes the backup | Run Setup again; automatic backup and rollback |
| **Access modes** | Full or Sandbox | Full or Standard; the Standard file browser also blocks links that lead outside the workspace |
| **Google extras** | Only when you ask | Optional pack, offered once |

**The same in both:** Tailscale and JupyterLab, Muse on the web, phone, or desktop, access before you sign in to Windows, a plain-text password file, and the MIT License. In both, the limited mode is not a sealed box: code still runs as your Windows user.

**Already using MuseForWindows? Update it before you move to MuseUnleashed.** The MuseUnleashed setup wizard supports only the latest version of MuseForWindows and the one before it. If yours is older, the wizard may not recognise it, so it cannot clean up the old files or adapt to your setup.

1. Sit at your PC and tell Muse: `/update-all`
2. Wait until Muse says the update is finished and the icon near the clock is green.
3. Run the MuseUnleashed setup wizard.

## If something goes wrong

Tell Muse which step you were on and the exact message. Usually one step failed, and only that step needs repeating. If you cannot see the icon, click the small **^** arrow near the clock. Do not turn off Windows security to get past a warning.

## License and security

MIT License, see [LICENSE](LICENSE). To report a security problem, see [SECURITY.md](SECURITY.md).
