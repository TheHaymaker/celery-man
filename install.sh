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
mkdir -p "$APP/scripts" "$HOME_DIR/cache" "$BIN"
cp "$SRC"/skills/celery-man/scripts/*.py "$APP/scripts/"
if [ -f "$SRC/skills/celery-man/scripts/mac_overlay.swift" ]; then
  cp "$SRC/skills/celery-man/scripts/mac_overlay.swift" "$APP/scripts/"
fi

if [ "$(uname -s)" = "Darwin" ] && [ -f "$APP/scripts/mac_overlay.swift" ] && command -v swiftc >/dev/null 2>&1; then
  MAC_HASH="$(shasum -a 256 "$APP/scripts/mac_overlay.swift" | cut -c1-8)"
  MAC_BIN="$HOME_DIR/cache/mac_overlay-$MAC_HASH"
  if [ ! -x "$MAC_BIN" ]; then
    echo "-> compiling macOS GPU transparent overlay helper"
    swiftc -O "$APP/scripts/mac_overlay.swift" -o "$MAC_BIN.tmp" && mv "$MAC_BIN.tmp" "$MAC_BIN" || rm -f "$MAC_BIN.tmp"
  fi
fi

echo "-> installing CLI $BIN/celery-man"
cat > "$BIN/celery-man" <<EOF
#!/bin/sh
unset PYTHONPATH
exec "$PY" "$APP/scripts/celery_man.py" "\$@"
EOF
chmod +x "$BIN/celery-man"

# Always install into the universal ~/.agents/skills/ standard (read by 50+ harnesses: OpenCode, Pi,
# Codex, Cursor, Windsurf, Cline, Roo, Goose, Zed, Copilot, Antigravity CLI, etc.) AND into every
# detected harness-specific global skills directory (real copies, not symlinks, so Antigravity App/IDE works).
install_skill_to() {
  mkdir -p "$1/celery-man/scripts"
  cp "$SRC/skills/celery-man/SKILL.md" "$1/celery-man/SKILL.md"
  cp "$SRC"/skills/celery-man/scripts/*.py "$1/celery-man/scripts/"
  if [ -f "$SRC/skills/celery-man/scripts/mac_overlay.swift" ]; then
    cp "$SRC/skills/celery-man/scripts/mac_overlay.swift" "$1/celery-man/scripts/"
  fi
  echo "-> skill installed: $1/celery-man/"
}

install_skill_to "$HOME/.agents/skills"

for entry in \
  "$HOME/.gemini:$HOME/.gemini/config/skills" \
  "$HOME/.gemini:$HOME/.gemini/skills" \
  "$HOME/.pi:$HOME/.pi/agent/skills" \
  "$HOME/.hermes:$HOME/.hermes/skills" \
  "$HOME/.claude:$HOME/.claude/skills" \
  "$HOME/.codex:$HOME/.codex/skills" \
  "$HOME/.config/opencode:$HOME/.config/opencode/skills" \
  "$HOME/.config/agents:$HOME/.config/agents/skills" \
  "$HOME/.config/goose:$HOME/.config/goose/skills" \
  "$HOME/.cursor:$HOME/.cursor/skills" \
  "$HOME/.copilot:$HOME/.copilot/skills" \
  "$HOME/.codeium/windsurf:$HOME/.codeium/windsurf/skills" \
  "$HOME/.cline:$HOME/.cline/skills" \
  "$HOME/.roo:$HOME/.roo/skills" \
  "$HOME/.openclaw:$HOME/.openclaw/skills" \
  "$HOME/.factory:$HOME/.factory/skills"; do
  detect="${entry%%:*}"
  target="${entry#*:}"
  if [ -d "$detect" ]; then
    install_skill_to "$target"
  fi
done
if [ -n "$extra_skill_dirs" ]; then
  printf '%s\n' "$extra_skill_dirs" | while IFS= read -r root; do
    [ -n "$root" ] || continue
    install_skill_to "$root"
  done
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
