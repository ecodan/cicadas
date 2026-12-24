# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
import os
import subprocess
import sys
from pathlib import Path

import headless_config as hc
from base import CicadasTest
from create_lifecycle import create_lifecycle
from emit_event import emit_event
from get_events import get_events

SCRIPTS: Path = Path(__file__).parent.parent / "src" / "cicadas" / "scripts"


class TestHeadlessConfig(CicadasTest):
    def setUp(self) -> None:
        super().setUp()
        (self.cicadas_dir / "drafts" / "x").mkdir()

    def test_configure_writes_and_merges(self) -> None:
        hc.write_presets("x", ["headless=true", "build_type=initiative", "requirements=req.md"])
        hc.write_presets("x", ["pace=doc", "references=a.md,b.md", "max_check_attempts=5"])
        cfg = json.loads((self.cicadas_dir / "drafts" / "x" / "emergence-config.json").read_text())
        self.assertEqual(cfg["references"], ["a.md", "b.md"])
        self.assertTrue(cfg["headless"])
        self.assertEqual(cfg["max_check_attempts"], 5)

    def test_rejects_policy_unknown_and_bad_values(self) -> None:
        for pair, code in [("mode=enforce", "policy_key"), ("bogus=1", "invalid_preset"), ("build_type=nope", "invalid_preset"), ("commit=maybe", "invalid_preset")]:
            with self.assertRaises(hc.ConfigError) as cm:
                hc.write_presets("x", [pair])
            self.assertEqual(cm.exception.code, code)

    def test_headless_requires_build_type_and_requirements(self) -> None:
        with self.assertRaises(hc.ConfigError):
            hc.write_presets("x", ["headless=true"])

    def test_invalid_name_and_missing_folder(self) -> None:
        with self.assertRaises(hc.ConfigError):
            hc.write_presets("Bad Name", ["pace=doc"])
        with self.assertRaises(hc.ConfigError):
            hc.write_presets("nofolder", ["pace=doc"])

    def test_approver_resolution_policy_wins(self) -> None:
        gp = self.root / "global.json"
        gp.write_text(json.dumps({"headless": {"approvers": ["g1"]}}))
        os.environ["CICADAS_GLOBAL_CONFIG"] = str(gp)
        try:
            self.assertEqual(hc.resolve_approvers(), ["g1"])
            (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"approvers": ["p1"]}))
            self.assertEqual(hc.resolve_approvers(), ["p1"])
        finally:
            del os.environ["CICADAS_GLOBAL_CONFIG"]
        self.assertEqual(hc.resolve_approvers(), ["p1"])

    def test_no_allowlist_is_empty(self) -> None:
        os.environ["CICADAS_GLOBAL_CONFIG"] = str(self.root / "missing.json")
        try:
            self.assertEqual(hc.resolve_approvers(), [])
        finally:
            del os.environ["CICADAS_GLOBAL_CONFIG"]

    def test_events_pre_kickoff_use_draft_folder(self) -> None:
        emit_event("x", "headless.started", {"a": 1})
        self.assertTrue((self.cicadas_dir / "drafts" / "x" / "events.jsonl").exists())
        self.assertFalse((self.cicadas_dir / "active" / "x").exists())
        self.assertEqual(len(get_events("x")), 1)

    def test_events_active_unchanged(self) -> None:
        (self.cicadas_dir / "active" / "y").mkdir()
        emit_event("y", "t.e", {})
        self.assertTrue((self.cicadas_dir / "active" / "y" / "events.jsonl").exists())
        emit_event("z", "t.e", {})  # no draft folder: legacy behaviour creates active/
        self.assertTrue((self.cicadas_dir / "active" / "z" / "events.jsonl").exists())

    def test_create_lifecycle_refuses_rebuild_when_headless(self) -> None:
        hc.write_presets("x", ["headless=true", "build_type=initiative", "requirements=r.md"])
        create_lifecycle("x")
        with self.assertRaises(SystemExit):
            create_lifecycle("x")
        create_lifecycle("x", force=True)

    def test_create_lifecycle_rebuilds_when_not_headless(self) -> None:
        create_lifecycle("x")
        create_lifecycle("x")

    def test_cli_configure_json(self) -> None:
        r = subprocess.run([sys.executable, str(SCRIPTS / "cicadas.py"), "headless", "configure", "x", "pace=doc", "--json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["written"], ["pace"])
        r = subprocess.run([sys.executable, str(SCRIPTS / "cicadas.py"), "headless", "configure", "x", "mode=enforce", "--json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["error"]["code"], "policy_key")
