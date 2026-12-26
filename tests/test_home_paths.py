# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Committed state files must not carry the user's home directory (and so their username)."""

import json
import os
import unittest
from pathlib import Path
from unittest import mock

from base import CicadasTest

import build_record
import emit_event
import utils


class TestHomePaths(CicadasTest):
    def setUp(self) -> None:
        super().setUp()
        self.home: str = str(Path(self.test_dir).resolve() / "home" / "someone")
        patcher = mock.patch.dict(os.environ, {"HOME": self.home})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_worktree_path_is_saved_short_and_loaded_full(self) -> None:
        target: Path = Path(self.test_dir) / "registry.json"
        full: str = f"{self.home}/code/repo-feat-x"
        data: dict = {"branches": {"feat/x": {"worktree_path": full, "intent": "x"}}}
        utils.save_json(target, data)
        self.assertNotIn(self.home, target.read_text())
        self.assertEqual(json.loads(target.read_text())["branches"]["feat/x"]["worktree_path"], "~/code/repo-feat-x")
        self.assertEqual(utils.load_json(target)["branches"]["feat/x"]["worktree_path"], full)
        self.assertEqual(data["branches"]["feat/x"]["worktree_path"], full, "caller's data is not changed")

    def test_paths_outside_home_and_lookalikes_are_untouched(self) -> None:
        for value in ("/tmp/repo-feat-x", f"{self.home}-else/repo", "~other/repo"):
            self.assertEqual(utils.shorten_home(value), value)
        self.assertEqual(utils.shorten_home(self.home), "~")
        self.assertEqual(utils.shorten_home([f"see {self.home}/a and {self.home}/b."]), ["see ~/a and ~/b."])

    def test_event_data_is_saved_short(self) -> None:
        emit_event.emit_event("demo", "worktree.created", {"worktree_path": f"{self.home}/code/repo"})
        text: str = (Path(self.test_dir) / ".cicadas" / "active" / "demo" / "events.jsonl").read_text()
        self.assertNotIn(self.home, text)
        self.assertIn("~/code/repo", text)

    def test_check_records_are_saved_short_but_the_worktree_log_is_not(self) -> None:
        folder: Path = Path(self.test_dir)
        build_record._append(folder / build_record.CHECKS_FILE, {"command": f"python3 {self.home}/code/repo/t.py"})
        self.assertNotIn(self.home, (folder / build_record.CHECKS_FILE).read_text())
        build_record._append(folder / build_record.WORKTREE_LOG, {"path": f"{self.home}/code/repo"})
        self.assertIn(self.home, (folder / build_record.WORKTREE_LOG).read_text())


if __name__ == "__main__":
    unittest.main()
