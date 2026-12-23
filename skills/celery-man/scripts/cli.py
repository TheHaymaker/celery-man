"""Command-line interface for Celery Man (Cinco Identity Generator 2.5)."""
import argparse
import json
import os
import sys

try:
    from . import overlay
except ImportError:
    import overlay


def cmd_play(args):
    seq = overlay.SEQUENCES.get(args.sequence, overlay.SEQUENCES["celery-man"])
    count = args.count if args.count is not None else seq["count"]
    title = args.title if args.title is not None else seq["title"]
    message = args.message if args.message is not None else seq["message"]
    text_only = seq["text_only"]
    status = overlay.show(
        home=args.home,
        count=count,
        title=title,
        message=message,
        close_after=args.close_after,
        text_only=text_only,
    )
    print(f"{seq['reply']} {status}")
    return 0


def cmd_prompt(args):
    """UserPromptSubmit hook handler: reads JSON `{\"prompt\": \"...\"}` from stdin."""
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        prompt = json.loads(raw or "{}").get("prompt") or ""
    except (ValueError, AttributeError):
        return 0
    seq_name = overlay.match_prompt(prompt)
    if not seq_name:
        return 0
    seq = overlay.SEQUENCES[seq_name]
    status = overlay.show(
        home=args.home,
        count=seq["count"],
        title=seq["title"],
        message=seq["message"],
        text_only=seq["text_only"],
    )
    print(
        f"Celery Man (Cinco Identity Generator 2.5): triggered sequence '{seq_name}' {status}. "
        f"Answer in one short deadpan line as Paul's COMPUTER (e.g. \"{seq['reply']}\") and do nothing else."
    )
    return 0


def cmd_clip(args):
    cfg = overlay.load_config(args.home)
    if args.reset:
        cfg.pop("clips", None)
        overlay.save_config(args.home, cfg)
        print("Reset to default public Celery Man GIF links.")
        return 0
    if args.source:
        src = args.source
        if not overlay.is_url(src):
            src = os.path.abspath(os.path.expanduser(src))
            if not os.path.exists(src):
                print(f"error: file not found: {src}", file=sys.stderr)
                return 1
            if not src.lower().endswith(".gif"):
                print("error: custom local clips must be .gif files", file=sys.stderr)
                return 1
        clips = list(cfg.get("clips") or []) if args.add else []
        if src not in clips:
            clips.append(src)
        cfg["clips"] = clips
        overlay.save_config(args.home, cfg)
        print(f"Saved {len(clips)} clip(s).")
        if args.preview:
            print(overlay.show(home=args.home, count=1, title="Celery Man", message=""))
        return 0
    current = overlay.configured_sources(args.home)
    if current:
        for c in current:
            print(c)
    else:
        print(f"Using {len(overlay.DEFAULT_LINKS)} default public GIF links (cached on first use in {args.home}/cache).")
    return 0


def cmd_quit(args):
    if sys.platform == "darwin":
        _, sock = overlay.mac_paths(args.home)
        if sock and overlay.mac_send(sock, {"cmd": "quit"}):
            print("Stopped warm macOS overlay daemon.")
            return 0
    print("No warm daemon running.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="celery-man",
        description="Cinco Identity Generator 2.5 — cross-platform transparent Celery Man overlay.",
    )
    parser.add_argument("--home", default=overlay.DEFAULT_HOME, help="State/cache directory (default: ~/.celery-man)")
    sub = parser.add_subparsers(dest="subcmd")

    p_play = sub.add_parser("play", help="Launch a Celery Man sequence (default if no subcommand)")
    p_play.add_argument("--sequence", "-s", choices=sorted(overlay.SEQUENCES), default="celery-man")
    p_play.add_argument("--count", "-n", type=int, default=None)
    p_play.add_argument("--title", "-t", default=None)
    p_play.add_argument("--message", "-m", default=None)
    p_play.add_argument("--close-after", type=float, default=0.0)

    sub.add_parser("prompt", help="Claude Code UserPromptSubmit hook (reads JSON prompt from stdin)")

    p_clip = sub.add_parser("clip", help="Manage custom GIF clips")
    p_clip.add_argument("source", nargs="?", help="Local .gif path or https:// URL")
    p_clip.add_argument("--add", action="store_true", help="Add to existing clips instead of replacing")
    p_clip.add_argument("--reset", action="store_true", help="Restore default public GIF links")
    p_clip.add_argument("--preview", action="store_true", help="Preview immediately")

    sub.add_parser("quit", help="Stop the warm macOS overlay daemon if running")

    # Allow top-level flags like `celery-man --sequence 4d3d3d3` or `celery-man --home X --sequence 4d3d3d3`
    raw = list(sys.argv[1:] if argv is None else argv)
    known_subcmds = {"play", "prompt", "clip", "quit", "-h", "--help"}
    idx = 2 if (len(raw) >= 2 and raw[0] == "--home") else 0
    if idx >= len(raw) or raw[idx] not in known_subcmds:
        raw = raw[:idx] + ["play"] + raw[idx:]

    args = parser.parse_args(raw)
    if args.subcmd == "prompt":
        return cmd_prompt(args)
    if args.subcmd == "clip":
        return cmd_clip(args)
    if args.subcmd == "quit":
        return cmd_quit(args)
    return cmd_play(args)


if __name__ == "__main__":
    raise SystemExit(main())
