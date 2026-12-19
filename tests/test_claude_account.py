"""Run with python3 -m unittest discover -s tests."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "claude/bin/claude-account"


class ClaudeAccountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.bin = self.home / "bin"
        self.bin.mkdir()
        fake = self.bin / "claude"
        fake.write_text(
            '#!/bin/sh\necho "config=${CLAUDE_CONFIG_DIR-unset} args=$*"\n'
        )
        fake.chmod(0o755)
        for account in ("work", "personal"):
            (self.bin / f"claude-{account}").symlink_to(SCRIPT)

        self.primary = self.home / ".claude"
        (self.primary / "hooks").mkdir(parents=True)
        (self.primary / "settings.json").write_text("{}\n")
        (self.primary / "CLAUDE.md").write_text("# shared\n")
        (self.primary / ".credentials.json").write_text("{}\n")
        for skill in ("mine", "synced", ".trash", ".hidden"):
            (self.primary / "skills" / skill).mkdir(parents=True)
        for entry in ("cache", "synced", "store", ".trash"):
            (self.primary / "plugins" / entry).mkdir(parents=True)
        (self.primary / "plugins/installed_plugins.json").write_text("{}\n")

    def run_account(self, name, *args):
        env = dict(os.environ, HOME=str(self.home), CLAUDE_CONFIG_DIR="/stale")
        env["PATH"] = f"{self.bin}{os.pathsep}{env['PATH']}"
        return subprocess.run(
            [str(self.bin / name), *args],
            env=env,
            capture_output=True,
            text=True,
        )

    def test_work_uses_default_config(self):
        result = self.run_account("claude-work", "--resume")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "config=unset args=--resume\n")
        self.assertFalse((self.home / ".claude-work").exists())

    def test_personal_shares_configuration_but_not_account_state(self):
        result = self.run_account("claude-personal", "-p", "hi")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = self.home / ".claude-personal"
        self.assertEqual(result.stdout, f"config={config} args=-p hi\n")
        self.assertEqual(config.stat().st_mode & 0o777, 0o700)

        for name in ("settings.json", "CLAUDE.md", "hooks"):
            self.assertEqual((config / name).readlink(), self.primary / name)
        for name in ("mine", ".hidden"):
            self.assertEqual(
                (config / "skills" / name).readlink(),
                self.primary / "skills" / name,
            )
        for name in ("cache", "installed_plugins.json"):
            self.assertEqual(
                (config / "plugins" / name).readlink(),
                self.primary / "plugins" / name,
            )
        for name in (
            ".credentials.json",
            "keybindings.json",
            "skills/synced",
            "skills/.trash",
            "plugins/synced",
            "plugins/store",
            "plugins/.trash",
        ):
            self.assertFalse((config / name).exists(), name)

    def test_relaunch_adds_new_entries_and_keeps_local_files(self):
        self.run_account("claude-personal")
        config = self.home / ".claude-personal"
        (config / "CLAUDE.md").unlink()
        (config / "CLAUDE.md").write_text("# personal\n")
        (self.primary / "skills/new").mkdir()

        result = self.run_account("claude-personal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((config / "CLAUDE.md").read_text(), "# personal\n")
        self.assertEqual(
            (config / "skills/new").readlink(), self.primary / "skills/new"
        )

    def test_rejects_direct_invocation(self):
        env = dict(os.environ, HOME=str(self.home))
        result = subprocess.run(
            [str(SCRIPT)], env=env, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("claude-<account>", result.stderr)
        self.assertFalse((self.home / ".claude-account").exists())
