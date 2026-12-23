"""Cross-platform single-window transparent Cinco Identity Generator 2.5 overlay.

Zero external dependencies (Python 3.9+ standard library only).

How it renders, best first:
- macOS: native AppKit/CoreAnimation single transparent NSWindow (`mac_overlay.swift`, compiled once)
  with GPU-animated CALayer tiles and warm UNIX-socket daemon reuse (~1.6 ms repeat, ~0% CPU).
- Windows: single borderless fullscreen Tk overlay using native DWM `-transparentcolor` transparency.
- Linux: single RGBA composited GTK3 overlay (`linux_overlay.py`, when PyGObject + compositor exist).
- Fallback everywhere: Tk windows, then Chromium-family browser in app mode, then default browser.

Clicking Dismiss (Esc), clicking any tile, or pressing Escape/Return/Space closes everything at once.
"""
import hashlib
import html
import json
import os
import pathlib
import random
import re
import shutil
import socket
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HOME = os.path.expanduser(os.environ.get("CELERY_MAN_HOME") or "~/.celery-man")

# Public GIF links (fetched on first use and cached locally; the repo stores only links, never copies).
DEFAULT_LINKS = [
    "https://media.tenor.com/gQBM94Hh9CsAAAAM/dance-dancing.gif",
    "https://media.tenor.com/1iOUXZFLpBgAAAAM/dance-dancing.gif",
    "https://i.gifer.com/origin/a6/a66e2cfa32ed09b76eb55bc7a446c518_w200.gif",
    "https://media.tenor.com/-jwpqNtyGDMAAAAM/paul-rudd-dancing.gif",
]

SEQUENCES = {
    "celery-man": {
        "title": "Celery Man",
        "count": 14,
        "message": "Yes, Paul.",
        "reply": "Yes, Paul. Celery Man, loaded.",
        "text_only": False,
    },
    "single": {
        "title": "Celery Man",
        "count": 1,
        "message": "",
        "reply": "Yes, Paul. Celery Man, loaded.",
        "text_only": False,
    },
    "4d3d3d3": {
        "title": "Celery Man",
        "count": 20,
        "message": "4d3d3d3 engaged.",
        "reply": "Yes, Paul. 4d3d3d3 engaged.",
        "text_only": False,
    },
    "tayne": {
        "title": "Tayne (BETA)",
        "count": 12,
        "message": "Now Tayne I can get into.",
        "reply": "I have a BETA sequence I have been working on. Loading Tayne.",
        "text_only": False,
    },
    "hat-wobble": {
        "title": "Tayne (BETA)",
        "count": 12,
        "message": "Hat wobble & Flarhgunnstow.",
        "reply": "Yes, Paul.",
        "text_only": False,
    },
    "flarhgunnstow": {
        "title": "Tayne (BETA)",
        "count": 12,
        "message": "Flarhgunnstow engaged.",
        "reply": "Yes, Paul.",
        "text_only": False,
    },
    "oyster": {
        "title": "Oyster",
        "count": 4,
        "message": "Printing out of Oyster smiling...",
        "reply": "Yes, Paul. Printing out of Oyster smiling.",
        "text_only": False,
    },
    "nude-tayne": {
        "title": "Paul's COMPUTER",
        "count": 1,
        "message": "Not computing. Please repeat.",
        "reply": "Not computing. Please repeat.",
        "text_only": True,
    },
}

OFF = ("0", "off", "false", "no", "never")
ON = ("1", "on", "true", "yes", "always", "force")
CARD = (360, 200)
BOX = (240, 360)

_CINCO_SLOTS = [
    (0.50, 0.28, False), (0.71, 0.48, True),  (0.30, 0.50, True),  (0.18, 0.42, True),
    (0.82, 0.38, True),  (0.45, 0.52, False), (0.28, 0.24, False), (0.72, 0.24, False),
    (0.58, 0.58, True),  (0.22, 0.64, False), (0.78, 0.64, False), (0.40, 0.22, True),
    (0.61, 0.28, True),  (0.34, 0.62, True),  (0.67, 0.60, True),  (0.50, 0.56, False),
    (0.20, 0.28, True),  (0.80, 0.50, True),  (0.38, 0.40, False), (0.62, 0.42, False),
]

# Natural-language prompt patterns (ordered most-specific first)
PROMPT_RULES = [
    ("nude-tayne", re.compile(r"\bnude\s+tayne\b", re.IGNORECASE)),
    ("4d3d3d3", re.compile(r"\b(?:kick\s+up(?:\s+the)?\s+)?4d3d3d3\b", re.IGNORECASE)),
    ("flarhgunnstow", re.compile(r"\bflarhgunnstow\b", re.IGNORECASE)),
    ("hat-wobble", re.compile(r"\bhat\s+wobble\b", re.IGNORECASE)),
    ("oyster", re.compile(r"\bprint\s*out\s+of\s+oyster\s+smiling\b|\boyster\s+smiling\b", re.IGNORECASE)),
    ("tayne", re.compile(r"\b(?:computer\b.*\btayne|load(?:\s+up)?\s+tayne|beta\s+sequence)\b", re.IGNORECASE | re.DOTALL)),
    ("celery-man", re.compile(r"\bcomputer\b.*\bcelery[\s-]*man\b|\bload(?:ing)?\s+up\s+(?:the\s+)?celery[\s-]*man\b|\bgive\s+me\s+celery[\s-]*man\b", re.IGNORECASE | re.DOTALL)),
]


def match_prompt(text):
    """Return the matched sequence name for natural-language prompt text, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    for seq_name, pattern in PROMPT_RULES:
        if pattern.search(text):
            return seq_name
    return None


def window_ok(environ=None, platform=None):
    """Return (True, '') when a window can be displayed, else (False, reason)."""
    e = os.environ if environ is None else environ
    p = platform or sys.platform
    setting = (e.get("CELERY_MAN_ENABLED") or e.get("FAM_CELEBRATE") or "").strip().lower()
    if setting in OFF:
        return False, "overlay disabled (CELERY_MAN_ENABLED=0)"
    if setting in ON:
        return True, ""
    if e.get("CI"):
        return False, "running in CI"
    ssh = any(e.get(k) for k in ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY"))
    if p == "darwin" or p.startswith("win"):
        if ssh:
            return False, "an SSH session"
        return True, ""
    if e.get("DISPLAY") or e.get("WAYLAND_DISPLAY"):
        return True, ""
    return False, "no display"


def is_url(value):
    return isinstance(value, str) and value.startswith("https://")


def _config_path(home):
    return os.path.join(home, "config.json")


def load_config(home):
    try:
        with open(_config_path(home), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(home, data):
    os.makedirs(home, exist_ok=True)
    tmp = _config_path(home) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, _config_path(home))


def configured_sources(home):
    raw = load_config(home).get("clips") or []
    return [s for s in raw if isinstance(s, str) and (is_url(s) or os.path.exists(s))]


def links_allowed(environ=None):
    e = os.environ if environ is None else environ
    return (e.get("CELERY_MAN_LINKS") or "1").strip().lower() not in OFF


def active_sources(home, environ=None):
    chosen = configured_sources(home)
    if chosen:
        return chosen
    if links_allowed(environ):
        return list(DEFAULT_LINKS)
    return []


def cache_path_for(url, home):
    return os.path.join(home, "cache", hashlib.sha256(url.encode("utf-8")).hexdigest()[:16] + ".gif")


def _cached_download(url, home):
    path = cache_path_for(url, home)
    if os.path.exists(path):
        return path
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "celery-man"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = r.read(20_000_000)
        if not data.startswith(b"GIF8"):
            return None
        with open(path, "wb") as f:
            f.write(data)
        return path
    except Exception:
        return None


def local_cached_gifs(home, environ=None):
    """Return already-cached local GIF paths without network I/O."""
    out = []
    for s in active_sources(home, environ):
        p = cache_path_for(s, home) if is_url(s) else s
        if p and os.path.exists(p) and p not in out:
            out.append(p)
    return out


def resolve_gifs(home, count=1, environ=None):
    """Ensure GIFs are cached locally (downloading up to 4 default clips for rich multi-window collages)."""
    pool = active_sources(home, environ)
    if not pool:
        return []
    want = 4 if count > 1 else 1
    out = []
    shuffled = list(pool)
    random.shuffle(shuffled)
    for s in shuffled:
        p = _cached_download(s, home) if is_url(s) else (s if os.path.exists(s) else None)
        if p and p not in out:
            out.append(p)
            if len(out) >= want:
                break
    return out


# ------------------------------------------------------------------ macOS Swift helper + UDS reuse

def _mac_source_path():
    p = os.path.join(HERE, "mac_overlay.swift")
    return p if os.path.exists(p) else None


def _mac_source_hash():
    src = _mac_source_path()
    if not src:
        return None
    try:
        with open(src, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:8]
    except OSError:
        return None


def mac_paths(home):
    h = _mac_source_hash()
    if not h:
        return None, None
    folder = os.path.join(home, "cache")
    return os.path.join(folder, f"mac_overlay-{h}"), os.path.join(folder, f"celery-{h}.sock")


def mac_ensure_compiled(home):
    src = _mac_source_path()
    bin_path, _ = mac_paths(home)
    if not src or not bin_path:
        return None
    if os.path.exists(bin_path) and os.access(bin_path, os.X_OK):
        return bin_path
    swiftc = shutil.which("swiftc")
    if not swiftc:
        return None
    os.makedirs(os.path.dirname(bin_path), exist_ok=True)
    tmp = f"{bin_path}.{os.getpid()}.tmp"
    try:
        r = subprocess.run([swiftc, "-O", src, "-o", tmp], capture_output=True, timeout=120)
        if r.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, bin_path)
            return bin_path
    except Exception:
        pass
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return None


def mac_send(sock_path, payload):
    if not sock_path or not os.path.exists(sock_path):
        return False
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.settimeout(0.25)
        s.connect(sock_path)
        s.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        return True
    except OSError:
        return False
    finally:
        s.close()


def mac_payload(gifs, title, count, close_after=0, message=""):
    gif_list = [p for p in (gifs or []) if p]
    return {
        "gif": gif_list[0] if gif_list else "",
        "gifs": gif_list,
        "title": title,
        "w": BOX[0],
        "h": BOX[1],
        "count": count,
        "close_after": close_after,
        "message": message or "",
    }


def _mac_launch_detached(bin_path, sock_path, gifs, title, count, close_after=0, message=""):
    gif_list = [p for p in (gifs or []) if p]
    args = [
        bin_path, "--daemon", sock_path,
        "\x1f".join(gif_list), title, str(BOX[0]), str(BOX[1]),
        str(count), str(close_after), message or "",
    ]
    subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True,
    )


def show(home=DEFAULT_HOME, count=14, title="Celery Man", message="Yes, Paul.",
         close_after=0, text_only=False):
    """Launch the overlay detached. Returns a short status string; never raises."""
    try:
        ok, why = window_ok()
        if not ok:
            return f"(no window: {why})"
        count = max(1, min(int(count), 40))

        # Fast path on macOS: reuse warm native overlay (~1.6 ms) or spawn compiled helper directly
        if sys.platform == "darwin":
            bin_path, sock_path = mac_paths(home)
            gifs = [] if text_only else local_cached_gifs(home)
            need_download = (not text_only) and (not gifs) and bool(active_sources(home))
            if not need_download and sock_path:
                payload = mac_payload(gifs, title, count, close_after=close_after, message=message)
                if mac_send(sock_path, payload):
                    return "(a window just opened)" if count == 1 else f"({count} windows are loading)"
                if bin_path and os.path.exists(bin_path) and os.access(bin_path, os.X_OK):
                    _mac_launch_detached(bin_path, sock_path, gifs, title, count, close_after, message)
                    return "(a window just opened)" if count == 1 else f"({count} windows are loading)"

        py = sys.executable or "python3"
        args = [
            py, os.path.abspath(__file__), "--render",
            "--home", home, "--count", str(count), "--title", title,
            "--close-after", str(close_after),
        ]
        if message:
            args += ["--message", message]
        if text_only:
            args.append("--text-only")
        opts = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        if os.name == "nt":
            quiet = os.path.join(os.path.dirname(py), "pythonw.exe")
            if os.path.exists(quiet):
                args[0] = quiet
            opts["creationflags"] = 0x00000008 | 0x00000200
        else:
            opts["start_new_session"] = True
        subprocess.Popen(args, **opts)
        return "(a window just opened)" if count == 1 else f"({count} windows are loading)"
    except Exception as err:
        return f"(no window: {type(err).__name__}: {err})"


# ------------------------------------------------------------------ Renderers (Linux / Windows / Tk / Browser)

def gif_delays(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return []
    out, i = [], data.find(b"\x21\xf9\x04")
    while i != -1:
        delay = int.from_bytes(data[i + 4:i + 6], "little") * 10
        out.append(delay if delay >= 20 else 100)
        i = data.find(b"\x21\xf9\x04", i + 8)
    return out


def _decode_tk_frames(root, path, box=BOX):
    import tkinter as tk
    if not path:
        return [], [100], CARD[0], CARD[1]
    frames = []
    while True:
        try:
            frames.append(tk.PhotoImage(master=root, file=path, format=f"gif -index {len(frames)}"))
        except tk.TclError:
            break
        if len(frames) > 600:
            break
    if not frames:
        raise ValueError("not a GIF Tk can read")
    w, h = frames[0].width(), frames[0].height()
    whole = [frames[0]]
    for fr in frames[1:]:
        img = tk.PhotoImage(master=root, width=w, height=h)
        img.tk.call(img, "copy", whole[-1])
        img.tk.call(img, "copy", fr, "-compositingrule", "overlay")
        whole.append(img)
    frames = whole
    bw, bh = box
    shrink = max(1, -(-w // bw), -(-h // bh))
    if shrink > 1:
        frames = [fr.subsample(shrink) for fr in frames]
        w, h = frames[0].width(), frames[0].height()
    return frames, gif_delays(path) or [100], w, h


def _linux_gtk_render(gifs, title, count, close_after, message):
    script = os.path.join(HERE, "linux_overlay.py")
    if not os.path.exists(script):
        return False
    candidates = []
    for exe in ("/usr/bin/python3", shutil.which("python3"), sys.executable):
        if exe and os.path.exists(exe) and exe not in candidates:
            candidates.append(exe)
    for py in candidates:
        try:
            r = subprocess.run(
                [py, script, "\x1f".join(gifs), title, str(BOX[0]), str(BOX[1]),
                 str(count), str(close_after), message or ""],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            if r.returncode == 0:
                return True
        except OSError:
            continue
    return False


def _win_tk_render(gifs, title, count, close_after, message):
    """Windows: single borderless Cinco 2.5 Tk overlay using DWM `-transparentcolor` transparency."""
    import tkinter as tk
    KEY = "#010203"
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-transparentcolor", KEY)
    root.configure(bg=KEY)

    clips = []
    for gp in (gifs or [])[:4]:
        try:
            fr, dl, gw, gh = _decode_tk_frames(root, gp, (260, 290))
            if fr:
                clips.append((fr, dl, gw, gh))
        except Exception:
            pass

    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{sw}x{sh}+0+0")

    title_h = 22
    show_terminal = (count > 1) or bool(message)
    usable_h = max(260, sh - 210) if show_terminal else sh - 48
    tile_labels = []
    tile_bars = []
    state = {"spawned": count, "four_d": 0}
    term_widgets = []

    def dismiss(_e=None):
        try:
            root.destroy()
        except tk.TclError:
            pass

    def bind_all(widget, fn):
        widget.bind("<Button-1>", fn)
        for child in widget.winfo_children():
            bind_all(child, fn)

    def make_cinco_box(x, y, w, h, cap, active=True):
        frame = tk.Frame(root, width=w, height=h, bg="#000000", bd=0, cursor="hand2")
        frame.pack_propagate(False)
        frame.place(x=x, y=y)
        bevel = tk.Frame(frame, bg="#cccccc", relief="raised", bd=2)
        bevel.pack(fill="both", expand=True, padx=1, pady=1)

        bar_bg = "#ffffff" if active else "#cccccc"
        txt_fg = "#000000" if active else "#666666"
        bar = tk.Frame(bevel, height=title_h, bg=bar_bg)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Frame(bevel, height=1, bg="#000000").pack(fill="x")

        b_left = tk.Label(bar, text="—", font=("Arial", 9, "bold"), fg="#000000", bg=bar_bg, width=3)
        b_left.pack(side="left", fill="y")
        tk.Frame(bar, width=1, bg="#888888").pack(side="left", fill="y")
        tlbl = tk.Label(bar, text=cap, font=("Arial", 9), fg=txt_fg, bg=bar_bg, anchor="w", padx=6)
        tlbl.pack(side="left", fill="both", expand=True)
        tk.Frame(bar, width=1, bg="#888888").pack(side="left", fill="y")
        b_dn = tk.Label(bar, text="▼", font=("Arial", 7), fg="#000000", bg=bar_bg, width=3)
        b_dn.pack(side="left", fill="y")
        tk.Frame(bar, width=1, bg="#888888").pack(side="left", fill="y")
        b_up = tk.Label(bar, text="▲", font=("Arial", 7), fg="#000000", bg=bar_bg, width=3)
        b_up.pack(side="left", fill="y")

        wrap = tk.Frame(bevel, bg="#666666")
        wrap.pack(fill="both", expand=True, padx=3, pady=3)
        content = tk.Frame(wrap, bg="#ffffff")
        content.pack(fill="both", expand=True, padx=1, pady=1)
        return frame, content, (bar, tlbl, b_left, b_dn, b_up)

    def raise_terminal():
        for w in term_widgets:
            try:
                w.lift()
            except tk.TclError:
                pass

    def spawn_tile(i):
        if tile_bars:
            pb, pt, pl, pd, pu = tile_bars[-1]
            for w in (pb, pl, pd, pu):
                try:
                    w.configure(bg="#cccccc")
                except tk.TclError:
                    pass
            try:
                pt.configure(bg="#cccccc", fg="#666666")
            except tk.TclError:
                pass

        if count == 1 and state["four_d"] == 0:
            cw = max(180, clips[0][2]) if clips else CARD[0]
            ch = max(140, clips[0][3]) if clips else CARD[1]
            tw, th = cw + 14, ch + title_h + 14
            x, y = max(12, (sw - tw) // 2), max(40, sh // 5)
        else:
            slot = _CINCO_SLOTS[i % len(_CINCO_SLOTS)]
            ring = i // len(_CINCO_SLOTS)
            tw = min(206 if slot[2] else 296, max(160, sw - 40))
            th = min(296 if slot[2] else 224, max(160, usable_h - 10))
            jx = int(((ring * 31 + i * 7) % 41 - 20) * (1.3 if ring > 0 else 0.35))
            jy = int(((ring * 23 + i * 11) % 31 - 15) * (1.3 if ring > 0 else 0.35))
            x = min(max(16, int(slot[0] * sw - tw / 2 + jx)), max(16, sw - tw - 16))
            y = min(max(16, int(slot[1] * usable_h - th / 2 + jy)), max(16, usable_h - th + 35))

        frame, content, bar_tuple = make_cinco_box(x, y, tw, th, title, active=True)
        tile_bars.append(bar_tuple)
        if clips:
            cidx = i % len(clips)
            lbl = tk.Label(content, image=clips[cidx][0][0], borderwidth=0, background="#ffffff", cursor="hand2")
            lbl.pack(fill="both", expand=True)
            tile_labels.append((lbl, cidx))
        else:
            content.configure(bg="#1F2A44")
            tk.Label(content, text=title, font=("Georgia", 24, "bold italic"),
                     foreground="#F6C448", background="#1F2A44").pack(expand=True)
        bind_all(frame, dismiss)
        raise_terminal()

    if show_terminal:
        tw = min(660, sw - 48)
        th = 100
        tx = (sw - tw) // 2
        ty = max(12, sh - 48 - th - 54)
        tframe, tcontent, _ = make_cinco_box(tx, ty, tw, th, "Paul's COMPUTER", active=True)
        tcontent.configure(bg="#000000")
        term_lbl = tk.Label(tcontent, text=message or "Yes, Paul.", font=("Consolas", 14),
                            fg="#ffffff", bg="#000000", anchor="nw", justify="left", padx=10, pady=8)
        term_lbl.pack(fill="both", expand=True)
        bind_all(tframe, dismiss)
        term_widgets.append(tframe)

        def kick_4d(_e=None):
            state["four_d"] += 1
            m = "4d3d3d3 engaged." if state["four_d"] == 1 else f"4d3d3d3 MAXIMUM (x{state['four_d']})."
            term_lbl.configure(text=m)
            start = state["spawned"]
            state["spawned"] += 8
            for k in range(8):
                root.after(55 * k, spawn_tile, start + k)

        by = ty + th + 8
        b1 = tk.Button(root, text="Kick up the 4d3d3d3", font=("Arial", 9, "bold"),
                       bg="#cccccc", fg="#000000", relief="raised", bd=2, padx=10, pady=4,
                       command=kick_4d, cursor="hand2")
        b2 = tk.Button(root, text="Dismiss (Esc)", font=("Arial", 9, "bold"),
                       bg="#cccccc", fg="#000000", relief="raised", bd=2, padx=10, pady=4,
                       command=dismiss, cursor="hand2")
        b1.place(x=sw // 2 - 155, y=by)
        b2.place(x=sw // 2 + 25, y=by)
        term_widgets.extend([b1, b2])

    for ev in ("<Escape>", "<Return>", "<space>"):
        root.bind(ev, dismiss)

    root.deiconify()
    root.attributes("-topmost", True)
    root.lift()
    spawn_tile(0)
    try:
        root.focus_force()
    except tk.TclError:
        pass
    for i in range(1, count):
        root.after(70 * i, spawn_tile, i)

    if clips:
        def make_stepper(cidx):
            frames, delays, _, _ = clips[cidx]
            def step(n=0):
                for lbl, idx in tile_labels:
                    if idx == cidx:
                        try:
                            lbl.configure(image=frames[n % len(frames)])
                        except tk.TclError:
                            pass
                root.after(delays[n % len(delays)], step, n + 1)
            return step
        for cidx in range(len(clips)):
            make_stepper(cidx)()

    if close_after > 0:
        root.after(int(close_after * 1000), dismiss)
    root.mainloop()


def _classic_tk_render(gifs, title, count, close_after):
    import tkinter as tk
    root = tk.Tk()
    frames, delays, w, h = _decode_tk_frames(root, gifs[0] if gifs else None, BOX)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    dx, dy = (28, 22) if count > 1 else (0, 0)
    x0 = max(0, (sw - w - dx * (count - 1)) // 2)
    y0 = max(20, (sh - h - dy * (count - 1)) // 2) if count > 1 else max(40, sh // 5)
    labels = []

    def dismiss(_e=None):
        try:
            root.destroy()
        except tk.TclError:
            pass

    def open_one(i):
        win = root if i == 0 else tk.Toplevel(root)
        win.title(title)
        if frames:
            lbl = tk.Label(win, image=frames[0], borderwidth=0, background="black", cursor="hand2")
            lbl.pack()
            labels.append(lbl)
        else:
            card = tk.Frame(win, width=w, height=h, background="#1F2A44", cursor="hand2")
            card.pack_propagate(False)
            card.pack()
            tk.Label(card, text=title, font=("Georgia", 26, "bold italic"), foreground="#F6C448",
                     background="#1F2A44").pack(expand=True)
        win.resizable(False, False)
        win.geometry(f"{w}x{h}+{x0 + dx * i}+{y0 + dy * i}")
        win.attributes("-topmost", True)
        win.lift()
        win.protocol("WM_DELETE_WINDOW", dismiss)
        win.bind("<Button-1>", dismiss)
        for ev in ("<Escape>", "<Return>", "<space>"):
            win.bind(ev, dismiss)

    open_one(0)
    for i in range(1, count):
        root.after(60 * i, open_one, i)

    def step(n=0):
        if not frames:
            return
        for lbl in labels:
            try:
                lbl.configure(image=frames[n % len(frames)])
            except tk.TclError:
                pass
        root.after(delays[n % len(delays)], step, n + 1)

    step()
    if close_after > 0:
        root.after(int(close_after * 1000), dismiss)
    root.mainloop()


def _browser_render(gifs, title, home, close_after):
    source = gifs[0] if gifs else ""
    if source and not is_url(source):
        source = pathlib.Path(os.path.abspath(source)).as_uri()
    w, h = BOX
    shown = (f'<img src="{html.escape(source)}" alt="{html.escape(title)}">' if source else
             f'<i style="font:bold italic 30px Georgia,serif;color:#F6C448">{html.escape(title)}</i>')
    page = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<style>html,body{{margin:0;height:100%;background:#111;display:flex;align-items:center;'
            f'justify-content:center;overflow:hidden;cursor:pointer}}img{{max-width:{w}px;max-height:{h}px}}</style>'
            f'</head><body onclick="window.close()">{shown}'
            f'<script>document.onkeydown=function(){{window.close()}};'
            f'{f"setTimeout(function(){{window.close()}},{int(close_after * 1000)});" if close_after else ""}'
            f'</script></body></html>')
    folder = os.path.join(home, "cache")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "celery-man.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    import webbrowser
    webbrowser.open(pathlib.Path(os.path.abspath(path)).as_uri(), new=1)


def render(home=DEFAULT_HOME, count=14, title="Celery Man", message="Yes, Paul.",
           close_after=0, text_only=False):
    """Run in the detached renderer process: downloads GIFs if needed and picks best native overlay."""
    gifs = [] if text_only else resolve_gifs(home, count=count)
    if sys.platform == "darwin":
        try:
            bin_path = mac_ensure_compiled(home)
            _, sock_path = mac_paths(home)
            if bin_path and sock_path:
                payload = mac_payload(gifs, title, count, close_after=close_after, message=message)
                if mac_send(sock_path, payload):
                    return
                _mac_launch_detached(bin_path, sock_path, gifs, title, count, close_after, message)
                return
        except Exception:
            pass
    elif os.name == "nt":
        try:
            _win_tk_render(gifs, title, count, close_after, message)
            return
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        try:
            if _linux_gtk_render(gifs, title, count, close_after, message):
                return
        except Exception:
            pass
    try:
        _classic_tk_render(gifs, title, count, close_after)
    except Exception:
        _browser_render(gifs, title, home, close_after)


def _arg(argv, flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else default


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--render" in a:
        try:
            render(
                home=_arg(a, "--home", DEFAULT_HOME),
                count=int(_arg(a, "--count", "14")),
                title=_arg(a, "--title", "Celery Man"),
                message=_arg(a, "--message", "") or "",
                close_after=float(_arg(a, "--close-after", "0")),
                text_only="--text-only" in a,
            )
        except Exception:
            pass
