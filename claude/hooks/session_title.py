#!/usr/bin/env python3
"""Claude Code hook: title sessions "<host>:<directory> · <topic>".

SessionStart sets the host and directory. UserPromptSubmit adds the topic:
the title Claude generated for the session once the transcript has one, and
the first prompt until then.

The title is what the Claude mobile app and claude.ai/code list for each
session, so this makes the machine and directory visible there.

Run with --install to register the hook in ~/.claude/settings.json.
"""

import json
import os
from pathlib import Path
import socket
import sys

MAX_PARTS = 3
MAX_TOPIC = 60
TAIL_BYTES = 1 << 20
EVENTS = ("SessionStart", "UserPromptSubmit")


def session_title(cwd, home=None, host=None):
    host = host or socket.gethostname().split(".")[0]
    home = Path(home or Path.home())
    path = Path(cwd)
    try:
        parts = ("~",) + path.relative_to(home).parts
    except ValueError:
        parts = path.parts
    if len(parts) > MAX_PARTS:
        parts = ("…",) + parts[-(MAX_PARTS - 1):]
    shown = "/".join(parts).replace("//", "/")
    return f"{host}:{shown}"


def topic(prompt):
    """First line of a prompt, shortened; empty for slash commands."""
    lines = [line.strip() for line in prompt.splitlines() if line.strip()]
    if not lines or lines[0].startswith("/"):
        return ""
    text = " ".join(lines[0].split())
    if len(text) > MAX_TOPIC:
        text = text[: MAX_TOPIC - 1].rstrip() + "…"
    return text


def ai_title(transcript_path):
    """Latest title Claude generated for the session, read from its transcript."""
    try:
        with open(transcript_path, "rb") as transcript:
            transcript.seek(0, os.SEEK_END)
            transcript.seek(max(0, transcript.tell() - TAIL_BYTES))
            lines = transcript.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError):
        return ""
    for line in reversed(lines):
        if '"ai-title"' not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if record.get("type") == "ai-title" and record.get("aiTitle"):
            return " ".join(record["aiTitle"].split())
    return ""


def new_title(event, host=None):
    """Title to set for a hook event, or None to leave the title alone."""
    host = host or socket.gethostname().split(".")[0]
    current = event.get("session_title") or ""
    place = session_title(event.get("cwd") or os.getcwd(), host=host)
    separator = " \u00b7 "
    has_subject = current.startswith(place + separator)
    # Titles this hook wrote, or Remote Control's automatic "<host>-<name>".
    # Anything else was chosen by the user, so keep it.
    automatic = current.startswith(host + "-")
    if current and current != place and not has_subject and not automatic:
        return None
    if event.get("hook_event_name") != "UserPromptSubmit":
        return None if current == place or has_subject else place
    # Prefer Claude's own title; until it exists, use the first real prompt.
    subject = ai_title(event.get("transcript_path"))
    if not subject and not has_subject:
        subject = topic(event.get("prompt") or "")
    if not subject:
        return None
    title = place + separator + subject
    return None if title == current else title


def run_hook():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    title = new_title(event)
    if title is None:
        return
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": event.get("hook_event_name") or "SessionStart",
                "sessionTitle": title,
            }
        },
        sys.stdout,
    )


def install(settings_path, command):
    settings_path = Path(settings_path)
    settings = {}
    if settings_path.exists():
        settings = json.loads(settings_path.read_text())
    changed = False
    for event in EVENTS:
        groups = settings.setdefault("hooks", {}).setdefault(event, [])
        if any(
            hook.get("command") == command
            for group in groups
            for hook in group.get("hooks", [])
        ):
            continue
        groups.append({"hooks": [{"type": "command", "command": command}]})
        changed = True
    if not changed:
        return False
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = settings_path.with_name(settings_path.name + ".tmp")
    temporary.write_text(json.dumps(settings, indent=2) + "\n")
    if settings_path.exists():
        temporary.chmod(settings_path.stat().st_mode & 0o777)
    temporary.replace(settings_path)
    return True


if __name__ == "__main__":
    if sys.argv[1:2] == ["--install"]:
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
        added = install(
            config / "settings.json", "python3 ~/.claude/hooks/session_title.py"
        )
        print("Registered" if added else "Already registered", "session title hook")
    else:
        run_hook()
