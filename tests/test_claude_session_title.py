"""Run with python3 -m unittest discover -s tests."""

import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "claude/hooks/session_title.py"
sys.path.insert(0, str(SCRIPT.parent))
import session_title  # noqa: E402


class SessionTitleTests(unittest.TestCase):
    def title(self, cwd):
        return session_title.session_title(cwd, home="/home/me", host="box")

    def test_home_relative(self):
        self.assertEqual(self.title("/home/me/Projects/vtk"), "box:~/Projects/vtk")
        self.assertEqual(self.title("/home/me"), "box:~")

    def test_deep_path_keeps_tail(self):
        self.assertEqual(self.title("/home/me/a/b/c/d"), "box:…/c/d")

    def test_outside_home(self):
        self.assertEqual(self.title("/tmp/x"), "box:/tmp/x")
        self.assertEqual(self.title("/"), "box:/")

    def test_windows_separators(self):
        cwd = PureWindowsPath("D:\\Projects\\dotfiles")
        self.assertEqual(self.title(cwd), "box:D:/Projects/dotfiles")

    def run_hook(self, event):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(event),
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout

    def test_hook_emits_title(self):
        output = json.loads(self.run_hook({"cwd": "/tmp/x"}))["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertTrue(output["sessionTitle"].endswith(":/tmp/x"))

    def test_hook_keeps_existing_title(self):
        self.assertEqual(self.run_hook({"cwd": "/tmp/x", "session_title": "mine"}), "")

    def prompt_title(self, prompt, current="", transcript=None):
        event = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/tmp/x",
            "prompt": prompt,
            "session_title": current,
            "transcript_path": transcript,
        }
        return session_title.new_title(event, host="box")

    def test_first_prompt_adds_topic(self):
        place = "box:/tmp/x"
        self.assertEqual(
            self.prompt_title("\n  Fix   the build\nmore detail", place),
            f"{place} · Fix the build",
        )
        self.assertEqual(self.prompt_title("Fix it"), f"{place} · Fix it")
        self.assertEqual(self.prompt_title("Fix it", "box-x"), f"{place} · Fix it")
        long_title = self.prompt_title("x" * 200, place)
        self.assertEqual(len(long_title), len(place) + 3 + session_title.MAX_TOPIC)
        self.assertTrue(long_title.endswith("…"))

    def test_prompt_leaves_title_alone(self):
        place = "box:/tmp/x"
        self.assertIsNone(self.prompt_title("/clear", place))
        self.assertIsNone(self.prompt_title("Next step", f"{place} · Fix it"))
        self.assertIsNone(self.prompt_title("Next step", "mine"))

    def test_generated_title_replaces_prompt_topic(self):
        place = "box:/tmp/x"
        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "session.jsonl"
            transcript.write_text(
                json.dumps({"type": "ai-title", "aiTitle": "Old"}) + "\n"
                + json.dumps({"type": "user", "message": '"ai-title"'}) + "\n"
                + json.dumps({"type": "ai-title", "aiTitle": "Build fixes"}) + "\n"
                + "not json \"ai-title\"\n"
            )
            for current in ("", "box-x", place, f"{place} · Fix it"):
                self.assertEqual(
                    self.prompt_title("Next", current, transcript),
                    f"{place} · Build fixes",
                )
            self.assertIsNone(
                self.prompt_title("Next", f"{place} · Build fixes", transcript)
            )
            self.assertIsNone(self.prompt_title("Next", "mine", transcript))

    def test_session_start(self):
        def start(current):
            event = {"cwd": "/tmp/x", "session_title": current}
            return session_title.new_title(event, host="box")

        self.assertEqual(start(""), "box:/tmp/x")
        self.assertEqual(start("box-x"), "box:/tmp/x")
        self.assertIsNone(start("box:/tmp/x"))
        self.assertIsNone(start("box:/tmp/x · Fix it"))
        self.assertIsNone(start("mine"))

    def test_prompt_hook_names_its_event(self):
        event = {"hook_event_name": "UserPromptSubmit", "cwd": "/tmp/x", "prompt": "Hi"}
        output = json.loads(self.run_hook(event))["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "UserPromptSubmit")

    def test_install_is_idempotent_and_preserves_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({"model": "x", "hooks": {"Stop": []}}))
            path.chmod(0o600)
            self.assertTrue(session_title.install(path, "cmd"))
            self.assertFalse(session_title.install(path, "cmd"))
            settings = json.loads(path.read_text())
            self.assertEqual(settings["model"], "x")
            self.assertEqual(settings["hooks"]["Stop"], [])
            for event in session_title.EVENTS:
                self.assertEqual(
                    settings["hooks"][event],
                    [{"hooks": [{"type": "command", "command": "cmd"}]}],
                )
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_install_copy_for_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / ".claude"
            config.mkdir()
            windows = "C:/Users/me/.claude"
            self.assertTrue(session_title.install_copy(config, windows))
            self.assertFalse(session_title.install_copy(config, windows))
            copy = config / "hooks/session_title.py"
            self.assertEqual(copy.read_bytes(), SCRIPT.read_bytes())
            command = 'python "C:/Users/me/.claude/hooks/session_title.py"'
            settings = json.loads((config / "settings.json").read_text())
            for event in session_title.EVENTS:
                self.assertEqual(
                    settings["hooks"][event],
                    [{"hooks": [{"type": "command", "command": command}]}],
                )
            # A changed hook is copied again without registering it twice.
            copy.write_text("stale")
            self.assertTrue(session_title.install_copy(config, windows))
            self.assertEqual(copy.read_bytes(), SCRIPT.read_bytes())
            settings = json.loads((config / "settings.json").read_text())
            self.assertEqual(len(settings["hooks"]["SessionStart"]), 1)


if __name__ == "__main__":
    unittest.main()
