"""Cross-platform test suite for Celery Man (Cinco Identity Generator 2.5)."""
import json
import os
import py_compile
import socket
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "celery-man", "scripts")
sys.path.insert(0, SCRIPTS)

import cli  # noqa: E402
import overlay  # noqa: E402


def test_natural_language_prompt_matching():
    # Positive triggers (all classic Cinco 2.5 / Celery Man sketch phrases)
    assert overlay.match_prompt("Computer, load up Celery Man please") == "celery-man"
    assert overlay.match_prompt("computer load up celery man") == "celery-man"
    assert overlay.match_prompt("give me celery-man") == "celery-man"
    assert overlay.match_prompt("kick up the 4d3d3d3") == "4d3d3d3"
    assert overlay.match_prompt("4d3d3d3") == "4d3d3d3"
    assert overlay.match_prompt("Can I see a hat wobble?") == "hat-wobble"
    assert overlay.match_prompt("and a flarhgunnstow?") == "flarhgunnstow"
    assert overlay.match_prompt("Give me a printout of Oyster smiling") == "oyster"
    assert overlay.match_prompt("Computer, load up Tayne") == "tayne"
    assert overlay.match_prompt("show me the beta sequence") == "tayne"
    assert overlay.match_prompt("Nude Tayne") == "nude-tayne"

    # Negative triggers (normal coding prompts must never fire)
    for benign in (
        "",
        "fix the celery task queue",
        "the computer is running slow today",
        "add a celery man test fixture to the repo",
        "refactor the oyster parser",
    ):
        assert overlay.match_prompt(benign) is None, benign


def test_window_ok_gating():
    ok = lambda e, p: overlay.window_ok(e, p)[0]  # noqa: E731
    assert ok({}, "darwin") and ok({}, "win32")
    assert not ok({}, "linux")
    assert ok({"DISPLAY": ":0"}, "linux") and ok({"WAYLAND_DISPLAY": "wayland-0"}, "linux")
    assert not ok({"SSH_CONNECTION": "1.2.3.4 5 6.7.8.9 22"}, "darwin")
    assert not ok({"CI": "true", "DISPLAY": ":0"}, "linux")
    assert not ok({"CELERY_MAN_ENABLED": "0"}, "darwin")
    assert ok({"CELERY_MAN_ENABLED": "1", "CI": "1"}, "linux")


def test_sequences_and_nude_tayne_safety():
    assert overlay.SEQUENCES["celery-man"]["message"] == "Yes, Paul."
    assert overlay.SEQUENCES["4d3d3d3"]["count"] == 20
    assert overlay.SEQUENCES["nude-tayne"]["text_only"] is True
    assert overlay.SEQUENCES["nude-tayne"]["message"] == "Not computing. Please repeat."


def test_clip_management_and_fast_cache():
    home = tempfile.mkdtemp()
    art = tempfile.mkdtemp()
    gif = os.path.join(art, "dance.gif")
    with open(gif, "wb") as f:
        f.write(b"GIF89a" + b"\0" * 20)

    assert cli.main(["--home", home, "clip", gif]) == 0
    assert overlay.configured_sources(home) == [gif]
    assert overlay.local_cached_gifs(home) == [gif]

    assert cli.main(["--home", home, "clip", "--reset"]) == 0
    assert overlay.configured_sources(home) == []


def test_cli_play_disabled_env(monkeypatch, capsys):
    home = tempfile.mkdtemp()
    monkeypatch.setenv("CELERY_MAN_ENABLED", "0")
    rc = cli.main(["--home", home, "--sequence", "4d3d3d3"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "4d3d3d3 engaged" in out
    assert "no window" in out


def test_cross_platform_helpers_and_uds_transport():
    linux_helper = os.path.join(SCRIPTS, "linux_overlay.py")
    mac_helper = os.path.join(SCRIPTS, "mac_overlay.swift")
    entry = os.path.join(SCRIPTS, "celery_man.py")
    assert os.path.exists(linux_helper)
    assert os.path.exists(mac_helper)
    assert os.path.exists(entry)
    py_compile.compile(linux_helper, doraise=True)
    py_compile.compile(entry, doraise=True)

    h = overlay._mac_source_hash()
    assert h and len(h) == 8

    if hasattr(socket, "AF_UNIX"):
        home = tempfile.mkdtemp()
        sock_path = os.path.join(home, "test.sock")
        received = []
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(sock_path)
        srv.listen(1)

        def accept_one():
            conn, _ = srv.accept()
            with conn:
                received.append(conn.recv(4096).decode("utf-8"))
            srv.close()

        t = threading.Thread(target=accept_one, daemon=True)
        t.start()
        payload = overlay.mac_payload(["/tmp/a.gif"], "Celery Man", 14, message="Yes, Paul.")
        assert overlay.mac_send(sock_path, payload) is True
        t.join(timeout=2)
        assert received and json.loads(received[0]) == payload
