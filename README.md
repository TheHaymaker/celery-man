<p align="center">
  <h1>Celery Man — Cinco Identity Generator 2.5</h1>
  <b>A standalone, cross-platform Agent Skill &amp; CLI that triggers on natural language across macOS, Linux, and Windows.</b><br>
  Inspired by Tim &amp; Eric's <i>Celery Man</i> sketch and <a href="https://celeryman.alexmeub.com/">celeryman.alexmeub.com</a>.
</p>

<p align="center">
  <img src="assets/celery-man-demo.gif" alt="Live recording of 'computer, load up Celery Man' launching the Cinco Identity Generator 2.5 transparent overlay" width="760">
</p>

<p align="center">
  <sub>
    Live recording of <code>computer, load up Celery Man</code> ·
    <a href="assets/celery-man-demo.mp4">MP4 video</a> ·
    <a href="assets/celery-man-macos.png">macOS PNG</a> ·
    <a href="assets/celery-man-linux.png">Linux PNG</a> ·
    <a href="assets/celery-man-windows.png">Windows PNG</a>
  </sub>
</p>

---

## Natural-language triggers

Works out of the box in **Antigravity (`agy` / IDE)**, **OpenCode**, **Pi**, **Codex**, **Hermes Agent**, **Claude Code**, **Cursor**, **Windsurf**, **Cline**, **Roo Code**, **Goose**, **GitHub Copilot**, **Gemini CLI**, and any harness supporting the open Agent Skills (`SKILL.md`) standard. Just talk to your agent like Paul talks to his computer:

| What you say | CLI command | Paul's COMPUTER |
|---|---|---|
| *"Computer, load up Celery Man"* (or `/celery-man`) | `celery-man --sequence celery-man` | `"Yes, Paul. Celery Man, loaded."` |
| *"Kick up the 4d3d3d3"* | `celery-man --sequence 4d3d3d3` | `"Yes, Paul. 4d3d3d3 engaged."` |
| *"Can I see a hat wobble?"* | `celery-man --sequence hat-wobble` | `"Yes, Paul."` |
| *"And a flarhgunnstow?"* | `celery-man --sequence flarhgunnstow` | `"Yes, Paul."` |
| *"Load up Tayne"* / *"Show me the beta sequence"* | `celery-man --sequence tayne` | `"I have a BETA sequence I have been working on. Loading Tayne."` |
| *"Give me a printout of Oyster smiling"* | `celery-man --sequence oyster` | `"Yes, Paul. Printing out of Oyster smiling."` |
| *"Nude Tayne"* *(safe text-only sketch gag — never NSFW)* | `celery-man --sequence nude-tayne` | `"Not computing. Please repeat."` |

Inside the overlay, click **Kick up the 4d3d3d3** to spawn another burst of dancing windows live, or click **Dismiss (Esc)** / click any tile / press `Esc`, `Return`, or `Space` to close everything in one action.

---

## Cross-platform showcase (macOS · Linux · Windows)

| macOS (AppKit + CoreAnimation GPU) | Linux (Ubuntu 24.04 · GTK3 RGBA) | Windows 11 (DWM `-transparentcolor`) |
|---|---|---|
| <img src="assets/celery-man-macos.png" alt="macOS Cinco 2.5 transparent Celery Man overlay" width="280"> | <img src="assets/celery-man-linux.png" alt="Linux GTK3 RGBA Cinco 2.5 transparent Celery Man overlay" width="280"> | <img src="assets/celery-man-windows.png" alt="Windows 11 DWM Cinco 2.5 transparent Celery Man overlay" width="280"> |

---

## Why 20 cascading windows don't tank performance

Spawning 20 real Tkinter windows and repainting each one on the CPU every GIF frame takes ~2.3 s cold (for a 136-frame GIF) and burns ongoing WindowServer/CPU time. Instead, the entire Cinco Identity Generator 2.5 collage renders inside **one transparent, click-through floating overlay**:

- **macOS (`skills/celery-man/scripts/mac_overlay.swift`):** compiled once on install (or first use). One borderless transparent `NSWindow` hosts all scattered retro Windows 3.1 / Cinco 2.5 `CALayer` tiles, CRT scanlines, `Paul's COMPUTER` terminal, and interactive buttons — sharing GPU `CAKeyframeAnimation`s at **~0% CPU** during playback. A warm UNIX-socket daemon caches decoded GIFs in RAM and exits cleanly after 10 minutes hidden idle (~156 ms cold decode for a 136-frame GIF, **~1.6 ms** warm repeat).
- **Windows (`_win_tk_render` in `skills/celery-man/scripts/overlay.py`):** one borderless fullscreen Tk overlay using native DWM `-transparentcolor` click-through transparency, mixing all cached GIFs across scattered Cinco 2.5 tiles with the `Paul's COMPUTER` terminal and interactive buttons.
- **Linux (`skills/celery-man/scripts/linux_overlay.py`):** one RGBA composited GTK3 overlay (X11 composited and Wayland via PyGObject + Cairo + `GdkPixbufAnimation`), falling back cleanly to Tk or a browser window when no compositor is present.
- **Single close escape hatch:** no auto-close timeout — click **Dismiss (Esc)**, click any tile, or press `Esc` / `Return` / `Space` to clear all layers and dismiss everything in one action.
- **Zero Python dependencies:** runs on stock Python 3.9+ standard library only.

---

## Install

### One-line install (recommended — works across 50+ harnesses via `skills.sh`)

```bash
npx skills add TheHaymaker/celery-man -g
```

Everything is self-contained inside `skills/celery-man/` (zero Python dependencies — pure Python 3.9+ stdlib, plus bundled macOS Swift &amp; Linux GTK3 overlay helpers), so `npx skills add` alone works out of the box with no extra install step.

### Optional standalone CLI + local installer

If you also want `celery-man` directly on your terminal `PATH`, pre-compiled macOS helper, or Claude Code's `UserPromptSubmit` hook:

#### macOS &amp; Linux

```bash
git clone https://github.com/TheHaymaker/celery-man
cd celery-man
./install.sh                      # installs `celery-man` CLI + copies skill to detected harnesses
./install.sh --skill-dir ~/path   # or target any custom skills directory
./install.sh --hook               # optional: Claude Code UserPromptSubmit hook
```

#### Windows (PowerShell)

```powershell
git clone https://github.com/TheHaymaker/celery-man
cd celery-man
powershell -ExecutionPolicy Bypass -File .\install.ps1
# optional custom harness: .\install.ps1 -SkillDir "C:\custom\skills"
```

`install.sh` / `install.ps1` copies real `SKILL.md` + `scripts/` bundles (not symlinks, so Antigravity App/IDE discovers them cleanly) into:

- **Universal Agent Skills** (`~/.agents/skills/` — always installed; read by 50+ harnesses including OpenCode, Pi, Codex, Antigravity CLI, Cursor, Windsurf, Cline, Roo Code, Goose, GitHub Copilot, Zed, Amp)
- **Antigravity (`agy` + App/IDE)** (`~/.gemini/config/skills/`) &amp; **Gemini CLI** (`~/.gemini/skills/`)
- **OpenCode** (`~/.config/opencode/skills/`)
- **Pi** (`~/.pi/agent/skills/`)
- **Codex** (`~/.codex/skills/`)
- **Claude Code** (`~/.claude/skills/`) &amp; **Hermes Agent** (`~/.hermes/skills/`)
- **Cursor**, **Windsurf**, **GitHub Copilot**, **Cline**, **Roo Code**, **Goose**, **OpenClaw**, **Droid** (when detected)

---

## Custom clips & safety

By default, the overlay fetches a few public Celery Man GIF links on first use and caches them locally in `~/.celery-man/cache` (the repo stores only links, never copies).

```bash
celery-man clip ~/clips/my-celery.gif --preview   # use your own local GIF
celery-man clip https://example.com/dance.gif --add
celery-man clip --reset                           # restore default public links
```

Overlays never open in CI, SSH sessions, headless Linux (no `DISPLAY` / `WAYLAND_DISPLAY`), or with `CELERY_MAN_ENABLED=0`. Set `CELERY_MAN_ENABLED=1` to force-enable.

## Running tests

```bash
python3 -m pytest tests/test_celery_man.py -v
```
