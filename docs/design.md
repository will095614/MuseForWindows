# Deliberate Design

> **Covers:** choices in this project that may look like mistakes, and why they were made.
> **Does not cover:** how to carry them out. Each one links to the document that does.
> **Read when:** you are reviewing, updating, or about to "fix" something that looks wrong or insecure.

These are the owner's decisions. Do not change them during an update, a repair, a cleanup, or a security review. If you think one is a problem, tell the user and leave it as it is.

## The bridge

1. **Sign-in through a password card.** Muse's cloud browser has none of the user's sign-ins. The user types credentials into the chat's password card, Muse uses them without seeing them, and the user completes 2-step checks. ([Google](google/accounts.md), [Tailscale](tailscale.md#turn-off-key-expiry))
2. **No installer, no version numbers, MIT licence, updates follow `master`.** The user pastes the link and Muse does the rest. `update-all` is an outline that starts from the online repo, so it does not go out of date and does not list what an update contains. ([update-all](../skills/update-all/SKILL.md))
3. **One folder.** The program, the Python environment, and the settings sit together, so removing it is clean and the user's own Jupyter is never touched. ([layout](architecture.md#one-folder), [separation](jupyter.md#separate-from-the-users-own-jupyter))
4. **The Jupyter folder depends on the mode, and each mode has its own complete commands.** Full shows all of `C:\`; sandbox shows only the workspace. The two command sets in [install-steps.md](install-steps.md) repeat each other on purpose, so a user can paste one without mixing them up.
5. **An administrator kernel in full mode, running before sign-in.** Muse can work after a restart with nobody signed in, from the web, the phone, or the desktop app. The official desktop app connects only after sign-in and cannot run commands; this project fills that gap.
6. **A plain-text password file.** It is on the user's own PC, they are warned about it, and they can delete it. Simple was chosen over clever.
7. **Tailscale key expiry is turned off.** Keys expire after 180 days, and the connection then stops with no warning. That does more harm than a key that does not expire, and Jupyter still needs its password. ([steps](tailscale.md#turn-off-key-expiry))
8. **`docs/` is written for Muse, the README for people.** `docs/` is a manual: exact, step by step, sometimes repetitive. The README says what this is and whether to install it. Keep steps out of the README and promotion out of `docs/`.
9. **Exit stops Jupyter and Tailscale.** The bridge is then fully off. It takes the whole PC off the private network, including other work that uses it, so Tray asks first. ([details](tray.md#exit))
10. **Everything Muse runs is hidden.** No windows, no stolen focus, nothing to close by accident. ([how](local-work.md#run-everything-hidden))
11. **Setup commands are visible.** The user pastes them and can check each one. `RunLocalMuse.bat` sits in the main folder and shows its progress.
12. **Cloud browser first.** Muse does not open the user's Chrome unless asked. ([browser.md](browser.md))
13. **Muse deletes its own kernels and no others.** Leaving them behind once built up 179 and blocked new ones. Deleting everyone's would kill other programs' work. ([kernels](local-work.md#kernels))
14. **Full and sandbox both stay.** The user chooses how much access to give and can change it later. ([switching](bridge-changes.md#switch-between-full-and-sandbox))
15. **Reports leave out the reasons.** The result, what it means, and the next step. Citing rules is noise to the user; explain when they ask. ([reporting](muse-guide.md#reporting))

## The optional Google channels

16. **agy runs only when the user asks.** Muse never decides a task is too hard and hands it over. ([routing](google/routing.md#only-when-the-user-asks))
17. **Ask for account, model, and level before each dispatch,** with options from `models.md`. Skip what the user already said.
18. **Never spend automatically.** No paid keys, no billing, no upgrades. A paid setup the user made is recorded and respected. ([spending](google/routing.md#never-spend-money))
19. **AI Studio gets default System instructions,** so the user does not paste them each time. The user's own text is never replaced without asking, and the wording exists in one place. ([text](../skills/call-ai-studio/SKILL.md#system-instructions))
20. **A check every 5 minutes after a dispatch.** These services never report back, so without it a stuck task looks like a running one. The check is removed when the work ends. ([progress](google/routing.md#check-progress))
21. **No model names, levels, or strength order in any document,** for all three platforms. `call-init` looks at what each platform offers now and records it in `models.md`; dispatches use that record. When models change, check again; no document needs editing. The one fixed rule is that Flash models are never used for dispatch. ([models](google/routing.md#models-come-from-modelsmd))
22. **agy is optional.** Without it the health check says `SKIP`, not `FAIL`.
23. **Several agy accounts, one at a time.** Switching means signing out and in again through the cloud browser, so nothing opens on the PC. Only account labels are recorded. ([switching](google/accounts.md#switch-agy-accounts))
24. **Google is the default, and the README says so.** The author uses Google's plans. Other providers are not supported until their rules are written; do not make them up.
