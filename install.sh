#!/usr/bin/env bash
# Install the standalone Celery Man (Cinco Identity Generator 2.5) CLI + Agent Skill.
#
#   ./install.sh                    install `celery-man` CLI, compile macOS GPU helper, install SKILL.md
#   ./install.sh --skill-dir PATH   also install SKILL.md into a custom harness skills directory
#   ./install.sh --hook             also register Claude Code's UserPromptSubmit hook for zero-latency triggers
set -euo pipefail
unset PYTHONPATH

SRC="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="${CELERY_MAN_HOME:-$HOME/.celery-man}"
APP="$HOME_DIR/app"
BIN="$HOME/.local/bin"
PY="${PYTHON:-$(command -v python3 || true)}"

if [ -z "$PY" ]; then
  echo "!! python3 not found on PATH" >&2
  exit 1
fi

want_hook=0
extra_skill_dirs=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --hook) want_hook=1; shift ;;
    --skill-dir)
      [ "$#" -ge 2 ] || { echo "!! --skill-dir requires a path" >&2; exit 2; }
      extra_skill_dirs="${extra_skill_dirs}${extra_skill_dirs:+
}$2"
      shift 2
      ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

echo "-> installing app in $APP"
mkdir -p "$APP/celery_man" "$HOME_DIR/cache" "$BIN"
cp "$SRC"/celery_man/*.py "$APP/celery_man/"
if [ -f "$SRC/celery_man/mac_overlay.swift" ]; then
  cp "$SRC/celery_man/mac_overlay.swift" "$APP/celery_man/"
fi

if [ "$(uname -s)" = "Darwin" ] && [ -f "$APP/celery_man/mac_overlay.swift" ] && command -v swiftc >/dev/null 2>&1; then
  MAC_HASH="$(shasum -a 256 "$APP/celery_man/mac_overlay.swift" | cut -c1-8)"
  MAC_BIN="$HOME_DIR/cache/mac_overlay-$MAC_HASH"
  if [ ! -x "$MAC_BIN" ]; then
    echo "-> compiling macOS GPU transparent overlay helper"
    swiftc -O "$APP/celery_man/mac_overlay.swift" -o "$MAC_BIN.tmp" && mv "$MAC_BIN.tmp" "$MAC_BIN" || rm -f "$MAC_BIN.tmp"
  fi
fi

echo "-> installing CLI $BIN/celery-man"
cat > "$BIN/celery-man" <<EOF
#!/bin/sh
unset PYTHONPATH
PYTHONPATH="$APP" exec "$PY" -m celery_man.cli "\$@"
EOF
chmod +x "$BIN/celery-man"

# Install Agent Skill into every detected harness skills root + ~/.agents/skills standard path
installed_skills=0
for root in \
  "$HOME/.agents/skills" \
  "$HOME/.pi/agent/skills" \
  "$HOME/.hermes/skills" \
  "$HOME/.claude/skills" \
  "$HOME/.codex/skills" \
  "$HOME/.config/opencode/skills" \
  "$HOME/.cursor/skills" \
  "$HOME/.gemini/skills"; do
  parent="$(dirname "$root")"
  if [ -d "$parent" ]; then
    mkdir -p "$root/celery-man"
    cp "$SRC/skills/celery-man/SKILL.md" "$root/celery-man/SKILL.md"
    echo "-> skill installed: $root/celery-man/SKILL.md"
    installed_skills=1
  fi
done
if [ -n "$extra_skill_dirs" ]; then
  printf '%s\n' "$extra_skill_dirs" | while IFS= read -r root; do
    [ -n "$root" ] || continue
    mkdir -p "$root/celery-man"
    cp "$SRC/skills/celery-man/SKILL.md" "$root/celery-man/SKILL.md"
    echo "-> skill installed: $root/celery-man/SKILL.md"
  done
  installed_skills=1
fi
if [ "$installed_skills" = 0 ]; then
  mkdir -p "$HOME/.agents/skills/celery-man"
  cp "$SRC/skills/celery-man/SKILL.md" "$HOME/.agents/skills/celery-man/SKILL.md"
  echo "-> skill installed: $HOME/.agents/skills/celery-man/SKILL.md"
fi

if [ "$want_hook" = 1 ]; then
  echo "-> registering Claude Code UserPromptSubmit hook in ~/.claude/settings.json"
  "$PY" - "$BIN/celery-man" <<'PYEOF'
import json, os, shutil, sys
path = os.path.expanduser("~/.claude/settings.json")
cmd = f'"{sys.argv[1]}" prompt'
data = {}
if os.path.exists(path):
    shutil.copy(path, path + ".bak-celery-man")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
prompts = data.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
for g in prompts:
    g["hooks"] = [h for h in g.get("hooks", []) if "celery-man\" prompt" not in h.get("command", "")]
prompts[:] = [g for g in prompts if g.get("hooks")]
prompts.append({"hooks": [{"type": "command", "command": cmd, "timeout": 5}]})
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
PYEOF
fi

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "!! add $BIN to your PATH (e.g. export PATH=\"$BIN:\$PATH\")" ;;
esac
echo "done. Try: celery-man --sequence celery-man"
