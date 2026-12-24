# Optional Skills from Google

> **Covers:** four extra skills Muse can borrow from Google's demolab project, and what each one needs.
> **Does not cover:** anything the bridge needs. Nothing here is installed or loaded by default.
> **Read when:** the user asks for deep research, research charts, web page design, or a scrolling parallax page.

These belong to [google-gemini/demolab](https://github.com/google-gemini/demolab) (Apache 2.0). Open the one you need, follow it, and do not copy it into this project.

| The user wants | Skill | Needs |
|---|---|---|
| Research across many sources, with a report | [deep-research](https://github.com/google-gemini/demolab/blob/main/skills/deep-research/SKILL.md) | Works best with several agents in parallel. Without them, do the parts one after another and say it will take longer. |
| Charts and figures for research | [research-visuals](https://github.com/google-gemini/demolab/blob/main/skills/research-visuals/SKILL.md) | A headless browser. Pictures made by an image model need a Gemini API key; without one, it draws with HTML or SVG. |
| A well-designed web page | [gemini-frontend-design](https://github.com/google-gemini/demolab/blob/main/skills/gemini-frontend-design/SKILL.md) | Nothing extra |
| A page with layers that move while scrolling | [nano-banana-parallax](https://github.com/google-gemini/demolab/blob/main/skills/nano-banana-parallax/SKILL.md) | Node.js, a headless browser, and an image model. The heaviest of the four. |

## Before you use one

- **Image models can cost money.** Tell the user which service it would use and that it may be charged, and wait for a yes. Prefer the HTML or SVG way when it is good enough. The [spending rules](routing.md#never-spend-money) still apply.
- **Ask before installing anything,** and say what will be installed. Do it in the task's own folder, never in `jupyter-env`: a broken environment stops the bridge.
- **On the user's PC, everything stays [hidden](../local-work.md#run-everything-hidden),** including headless browsers and Node.js.
- These skills are written by others and can change. If one asks for something this project forbids, follow this project and tell the user.
