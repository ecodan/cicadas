# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import harness_registry as hr
import install_skill as sk

REPO: Path = Path(__file__).resolve().parents[1]
CLI: Path = REPO / "src" / "cicadas" / "scripts" / "cicadas.py"


class InstallTest(unittest.TestCase):
    companions: tuple[str, ...] = ()  # tests about one skill run without companions; TestCompanions uses the shipped ones

    def setUp(self) -> None:
        patcher = mock.patch.object(sk, "COMPANION_SKILLS", self.companions)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.home = Path(tempfile.mkdtemp(prefix="skill-home-"))
        self.cwd = Path(tempfile.mkdtemp(prefix="skill-cwd-"))
        self.env: dict[str, str] = {"HOME": str(self.home)}
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(shutil.rmtree, self.cwd, True)

    def run_cli(self, *argv: str) -> tuple[int, dict[str, Any]]:
        return sk.run(list(argv), self.env, self.cwd)

    def actions(self, out: dict[str, Any]) -> dict[str, str]:
        return {r["agent"]: r["action"] for r in out["results"]}

    @property
    def claude(self) -> Path:
        return self.home / ".claude" / "skills" / "cicadas"


class TestTargets(InstallTest):
    def test_default_destinations(self) -> None:
        code, out = self.run_cli("--agent", "claude-code,codex,antigravity,rovodev")
        self.assertEqual(code, 0)
        # Corrected paths: Codex documents ~/.agents/skills, Antigravity documents ~/.gemini/config/skills.
        for rel in (".claude/skills/cicadas", ".agents/skills/cicadas", ".gemini/config/skills/cicadas", ".rovodev/skills/cicadas"):
            d = self.home / rel
            for need in ("SKILL.md", "emergence", "rubrics", "headless", "templates", sk.STAMP_NAME):
                self.assertTrue((d / need).exists(), f"{rel}/{need}")

    def test_codex_home_no_longer_moves_the_install(self) -> None:
        # CODEX_HOME only mattered for the old ~/.codex/skills location, which Codex's docs do not list.
        self.env["CODEX_HOME"] = str(self.home / "elsewhere")
        self.run_cli("--agent", "codex")
        self.assertTrue((self.home / ".agents" / "skills" / "cicadas" / "SKILL.md").exists())
        self.assertFalse((self.home / "elsewhere").exists())
        self.assertFalse((self.home / ".codex").exists())

    def test_unknown_agent_exits_1_and_lists_supported(self) -> None:
        code, out = self.run_cli("--agent", "bogus")
        self.assertEqual(code, 1)
        self.assertIn("claude-code", out["error"])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_validation_happens_before_any_write(self) -> None:
        code, _ = self.run_cli("--agent", "claude-code,bogus")
        self.assertEqual(code, 1)
        self.assertFalse(self.claude.exists())

    def test_cursor_installs_native_skill_dir_at_both_scopes(self) -> None:
        # Cursor now installs a native skill folder (user or project) instead of a verbatim .mdc rule.
        for argv, base in ((("--agent", "cursor"), self.home), (("--agent", "cursor", "--project"), self.cwd)):
            code, out = self.run_cli(*argv)
            self.assertEqual(code, 0)
            d = base / ".cursor" / "skills" / "cicadas"
            for need in ("SKILL.md", "scripts", "templates"):
                self.assertTrue((d / need).exists(), f"{d}/{need}")
        self.assertFalse((self.cwd / ".cursor" / "rules").exists())

    def test_all_skips_cursor_with_a_note(self) -> None:
        code, out = self.run_cli("--agent", "all")
        self.assertEqual(code, 0)
        self.assertNotIn("cursor", self.actions(out))
        self.assertTrue(any("cursor" in n for n in out["notes"]))

    def test_dest_needs_one_agent(self) -> None:
        self.assertEqual(self.run_cli("--agent", "codex,claude-code", "--dest", str(self.cwd))[0], 1)
        code, _ = self.run_cli("--agent", "codex", "--dest", str(self.cwd / "skills"))
        self.assertEqual(code, 0)
        self.assertTrue((self.cwd / "skills" / "cicadas" / "SKILL.md").exists())


class TestDecisionTable(InstallTest):
    def test_absent_installs_and_second_run_is_unchanged(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        before = (stamp.read_text(), stamp.stat().st_mtime_ns, (self.claude / "SKILL.md").stat().st_mtime_ns)
        code, out = self.run_cli("--agent", "claude-code")
        self.assertEqual((code, self.actions(out)["claude-code"]), (0, "unchanged"))
        self.assertEqual(before, (stamp.read_text(), stamp.stat().st_mtime_ns, (self.claude / "SKILL.md").stat().st_mtime_ns))

    def test_stamped_different_version_is_outdated_then_updated(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["version"] = "0.0.1"
        stamp.write_text(json.dumps(data))
        (self.claude / "SKILL.md").write_text("old")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "outdated")
        self.assertEqual((self.claude / "SKILL.md").read_text(), "old")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--update")[1])["claude-code"], "updated")
        self.assertEqual((self.claude / "SKILL.md").read_text(), (sk.SOURCE_DIR / "SKILL.md").read_text())

    def test_foreign_directory_skipped_and_force_replaces(self) -> None:
        self.claude.mkdir(parents=True)
        (self.claude / "mine.txt").write_text("keep")
        for extra in ((), ("--update",)):
            self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", *extra)[1])["claude-code"], "skipped")
        self.assertTrue((self.claude / "mine.txt").exists())
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--force")[1])["claude-code"], "replaced")
        self.assertFalse((self.claude / "mine.txt").exists())

    def test_foreign_symlink_skipped_and_force_replaces(self) -> None:
        other = self.cwd / "other"
        other.mkdir()
        self.claude.parent.mkdir(parents=True)
        self.claude.symlink_to(other)
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--update")[1])["claude-code"], "skipped")
        self.assertTrue(self.claude.is_symlink())
        self.run_cli("--agent", "claude-code", "--force")
        self.assertFalse(self.claude.is_symlink())
        self.assertTrue((self.claude / "SKILL.md").exists())

    def test_link_mode_and_copy_over_link(self) -> None:
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--link")[1])["claude-code"], "installed")
        self.assertTrue(self.claude.is_symlink())
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--link")[1])["claude-code"], "unchanged")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "skipped")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--force")[1])["claude-code"], "replaced")
        self.assertFalse(self.claude.is_symlink())

    def test_edited_source_tree_counts_as_changed(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["tree_hash"] = "different"
        stamp.write_text(json.dumps(data))
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "outdated")


class TestOtherModes(InstallTest):
    def test_dry_run_writes_nothing(self) -> None:
        code, out = self.run_cli("--agent", "claude-code,codex", "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(set(self.actions(out).values()), {"would-be-installed"})
        self.assertEqual(list(self.home.iterdir()), [])

    def test_uninstall_removes_only_owned(self) -> None:
        # The foreign directory sits at Codex's corrected path (~/.agents/skills); Antigravity now installs to ~/.gemini/config/skills.
        self.run_cli("--agent", "claude-code,antigravity")
        foreign = self.home / ".agents" / "skills" / "cicadas"
        foreign.mkdir(parents=True)
        (foreign / "x").write_text("x")
        code, out = self.run_cli("--agent", "claude-code,codex,antigravity,rovodev", "--uninstall")
        self.assertEqual(code, 0)
        acts = self.actions(out)
        self.assertEqual((acts["claude-code"], acts["codex"], acts["antigravity"], acts["rovodev"]), ("removed", "skipped", "removed", "absent"))
        self.assertFalse(self.claude.exists())
        self.assertTrue((foreign / "x").exists())

    def test_uninstall_removes_link_to_source(self) -> None:
        self.run_cli("--agent", "claude-code", "--link")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--uninstall")[1])["claude-code"], "removed")
        self.assertFalse(self.claude.is_symlink())

    def test_caches_are_not_copied(self) -> None:
        cache = sk.SOURCE_DIR / "scripts" / "__pycache__"
        cache.mkdir(exist_ok=True)
        self.run_cli("--agent", "claude-code")
        self.assertFalse((self.claude / "scripts" / "__pycache__").exists())

    def test_installed_copy_passes_validate_skill(self) -> None:
        self.run_cli("--agent", "claude-code")
        r = subprocess.run([sys.executable, str(CLI), "validate-skill", str(self.claude)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


def expected_user_dir(h: hr.Harness, home: Path) -> Path:
    base = home / ".config" if h.user_base == "xdg" else home
    assert h.user_dir is not None
    return base / h.user_dir / "cicadas"


class TestRegistryDrivenInstall(InstallTest):
    def test_every_agent_installs_at_its_user_path(self) -> None:
        for h in hr.REGISTRY:
            if h.user_dir is None:
                continue
            code, out = self.run_cli("--agent", h.name)
            self.assertEqual(code, 0, h.name)
            self.assertTrue((expected_user_dir(h, self.home) / "SKILL.md").exists(), h.name)
            self.assertIn(h.name, out["results"][0]["agents"])

    def test_every_agent_with_a_project_dir_installs_in_the_project(self) -> None:
        for h in hr.REGISTRY:
            if h.project_dir is None:
                continue
            code, out = self.run_cli("--agent", h.name, "--project")
            self.assertEqual(code, 0, h.name)
            self.assertTrue((self.cwd / h.project_dir / "cicadas" / "SKILL.md").exists(), h.name)
            self.assertEqual(out["results"][0]["scope"], "project")

    def test_project_flag_for_agent_without_project_dir_fails_before_writing(self) -> None:
        code, out = self.run_cli("--agent", "claude-code,rovodev", "--project")
        self.assertEqual(code, 1)
        self.assertIn("rovodev has no project skills folder", out["error"])
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_project_install_adds_trust_note(self) -> None:
        _, out = self.run_cli("--agent", "claude-code", "--project")
        self.assertIn(sk.PROJECT_NOTE, out["notes"])

    def test_xdg_config_home_moves_opencode(self) -> None:
        self.env["XDG_CONFIG_HOME"] = str(self.home / "xdg")
        self.run_cli("--agent", "opencode")
        self.assertTrue((self.home / "xdg" / "opencode" / "skills" / "cicadas" / "SKILL.md").exists())
        self.assertFalse((self.home / ".config").exists())

    def test_aliases_are_accepted(self) -> None:
        code, out = self.run_cli("--agent", "claude,gemini")
        self.assertEqual(code, 0)
        self.assertEqual([r["agent"] for r in out["results"]], ["claude-code", "gemini-cli"])

    def test_unknown_error_lists_registry_names(self) -> None:
        _, out = self.run_cli("--agent", "bogus")
        for n in hr.all_names():
            self.assertIn(n, out["error"])


class TestGrouping(InstallTest):
    def test_shared_directory_is_written_once_and_lists_every_agent(self) -> None:
        code, out = self.run_cli("--agent", "codex,gemini-cli,agents-shared")
        self.assertEqual(code, 0)
        self.assertEqual(len(out["results"]), 1)
        self.assertEqual(out["results"][0]["agents"], ["codex", "gemini-cli", "agents-shared"])
        self.assertEqual(out["results"][0]["agent"], "codex")
        self.assertTrue((self.home / ".agents" / "skills" / "cicadas" / "SKILL.md").exists())

    def test_opencode_is_not_grouped_with_the_shared_folder(self) -> None:
        _, out = self.run_cli("--agent", "opencode,agents-shared")
        self.assertEqual(len(out["results"]), 2)

    def test_all_installs_each_directory_once(self) -> None:
        code, out = self.run_cli("--agent", "all")
        self.assertEqual(code, 0)
        paths = [r["path"] for r in out["results"]]
        self.assertEqual(len(paths), len(set(paths)))
        served = {a for r in out["results"] for a in r["agents"]}
        self.assertEqual(served, set(hr.supported_names()))

    def test_all_in_project_scope_skips_agents_without_project_dir_only_if_supported(self) -> None:
        code, out = self.run_cli("--agent", "all", "--project")
        self.assertEqual(code, 0)
        self.assertEqual({a for r in out["results"] for a in r["agents"]}, set(hr.supported_names()))

    def test_dry_run_groups_and_writes_nothing(self) -> None:
        _, out = self.run_cli("--agent", "codex,agents-shared", "--dry-run")
        self.assertEqual(len(out["results"]), 1)
        self.assertEqual(out["results"][0]["action"], "would-be-installed")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_second_agent_in_a_shared_dir_reports_unchanged(self) -> None:
        self.run_cli("--agent", "codex")
        _, out = self.run_cli("--agent", "codex,gemini-cli")
        self.assertEqual(out["results"][0]["action"], "unchanged")
        self.assertEqual(out["results"][0]["agents"], ["codex", "gemini-cli"])

    def test_uninstall_one_shared_dir_removes_it_once(self) -> None:
        self.run_cli("--agent", "codex")
        _, out = self.run_cli("--agent", "codex,agents-shared", "--uninstall")
        self.assertEqual([r["action"] for r in out["results"]], ["removed"])

    def test_group_targets_merges_and_marks_experimental(self) -> None:
        p = self.cwd / "a"
        got = sk.group_targets([("x", p, "user", "supported"), ("y", self.cwd / "b", "user", "supported"), ("z", p, "user", "experimental")])
        self.assertEqual([(t.agents, t.status) for t in got], [(("x", "z"), "experimental"), (("y",), "supported")])


class TestExperimental(InstallTest):
    def test_all_skips_experimental_with_a_note(self) -> None:
        _, out = self.run_cli("--agent", "all")
        self.assertTrue(any(n.startswith("skipped experimental") and "cursor" in n for n in out["notes"]))
        for r in out["results"]:
            self.assertEqual(r["status"], "supported")

    def test_explicit_experimental_installs(self) -> None:
        code, out = self.run_cli("--agent", "windsurf")
        self.assertEqual(code, 0)
        self.assertEqual(out["results"][0]["status"], "experimental")
        self.assertTrue((self.home / ".codeium" / "windsurf" / "skills" / "cicadas" / "SKILL.md").exists())


class TestCompatibility(InstallTest):
    def test_json_keeps_old_keys_and_adds_new_ones(self) -> None:
        _, out = self.run_cli("--agent", "claude-code")
        self.assertTrue({"ok", "version", "notes", "results"} <= set(out))
        self.assertTrue({"agent", "path", "action", "reason", "agents", "scope", "status"} <= set(out["results"][0]))

    def test_old_stamp_without_optional_keys_is_still_owned(self) -> None:
        self.claude.mkdir(parents=True)
        (self.claude / "SKILL.md").write_text("old")
        (self.claude / sk.STAMP_NAME).write_text(json.dumps({"version": "0.0.1"}))
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--update")[1])["claude-code"], "updated")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--uninstall")[1])["claude-code"], "removed")

    def test_tree_hash_is_computed_once_per_run(self) -> None:
        with mock.patch.object(sk, "tree_hash", wraps=sk.tree_hash) as spy:
            self.run_cli("--agent", "claude-code,antigravity,opencode")
        self.assertEqual(spy.call_count, 1)

    def test_target_agent_property_is_first_agent(self) -> None:
        targets, _ = sk.resolve_targets(["codex", "gemini-cli"], self.env, None, False, self.cwd)
        self.assertEqual((len(targets), targets[0].agent, targets[0].agents), (1, "codex", ("codex", "gemini-cli")))

    def test_constants_still_exported(self) -> None:
        for n in ("claude-code", "codex", "antigravity", "rovodev", "cursor"):
            self.assertIn(n, sk.ALL_AGENTS)


class TestLegacyRuleRecognition(InstallTest):
    def test_old_installer_output_is_recognized(self) -> None:
        rule = self.cwd / "cicadas.mdc"
        rule.write_text((sk.SOURCE_DIR / "SKILL.md").read_text())
        self.assertTrue(sk.is_cicadas_rule(rule))

    def test_other_files_are_not(self) -> None:
        rule = self.cwd / "other.mdc"
        rule.write_text("---\ndescription: mine\nalwaysApply: true\n---\nbody\n")
        self.assertFalse(sk.is_cicadas_rule(rule))
        rule.write_text("no frontmatter name: cicadas")
        self.assertFalse(sk.is_cicadas_rule(rule))
        self.assertFalse(sk.is_cicadas_rule(self.cwd / "missing.mdc"))


def snapshot(root: Path) -> dict[str, str]:
    """Names and contents of everything under root, to prove a command wrote nothing."""
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        rel = str(p.relative_to(root))
        if p.is_symlink():
            out[rel] = f"link:{os.readlink(p)}"
        elif p.is_file():
            out[rel] = p.read_bytes().hex()
        else:
            out[rel] = "dir"
    return out


class DetectTest(InstallTest):
    def make_exe(self, name: str) -> Path:
        bindir = self.cwd / "bin"
        bindir.mkdir(exist_ok=True)
        exe = bindir / name
        exe.write_text("#!/bin/sh\n")
        exe.chmod(0o755)
        self.env["PATH"] = str(bindir)
        return exe


class TestDetect(DetectTest):
    def test_detect_reports_exactly_what_is_present(self) -> None:
        (self.home / ".gemini").mkdir()
        self.make_exe("opencode")
        code, out = self.run_cli("--detect")
        self.assertEqual(code, 0)
        self.assertEqual({d["agent"] for d in out["detected"]}, {"gemini-cli", "opencode"})
        evidence = {d["agent"]: d["evidence"] for d in out["detected"]}
        self.assertIn(str(self.home / ".gemini"), evidence["gemini-cli"])
        self.assertIn("executable", evidence["opencode"])

    def test_detect_with_nothing_present(self) -> None:
        code, out = self.run_cli("--detect")
        self.assertEqual((code, out["detected"]), (0, []))
        self.assertTrue(any("no supported or experimental harness" in n for n in out["notes"]))

    def test_detect_does_not_fall_back_to_the_real_path(self) -> None:
        self.env.pop("PATH", None)
        _, out = self.run_cli("--detect")
        self.assertEqual(out["detected"], [])

    def test_detect_never_writes(self) -> None:
        (self.home / ".claude").mkdir()
        before = (snapshot(self.home), snapshot(self.cwd))
        self.run_cli("--detect")
        self.assertEqual(before, (snapshot(self.home), snapshot(self.cwd)))

    def test_detect_cannot_be_combined_with_agent(self) -> None:
        code, out = self.run_cli("--detect", "--agent", "codex")
        self.assertEqual(code, 1)
        self.assertIn("--detect cannot be combined", out["error"])

    def test_detected_selector_installs_only_supported_detected_agents(self) -> None:
        (self.home / ".claude").mkdir()
        (self.home / ".cursor").mkdir()
        code, out = self.run_cli("--agent", "detected")
        self.assertEqual(code, 0)
        self.assertEqual([r["agent"] for r in out["results"]], ["claude-code"])
        self.assertTrue(any("detected but experimental" in n and "cursor" in n for n in out["notes"]))
        self.assertFalse((self.home / ".cursor" / "skills").exists())

    def test_detected_with_nothing_writes_nothing(self) -> None:
        before = snapshot(self.home)
        code, out = self.run_cli("--agent", "detected")
        self.assertEqual((code, out["results"]), (0, []))
        self.assertTrue(any("no supported harness detected" in n for n in out["notes"]))
        self.assertEqual(before, snapshot(self.home))

    def test_detected_combines_with_named_agents(self) -> None:
        (self.home / ".claude").mkdir()
        _, out = self.run_cli("--agent", "detected,agents-shared")
        self.assertEqual({r["agent"] for r in out["results"]}, {"claude-code", "agents-shared"})

    def test_unknown_error_mentions_detected_selector(self) -> None:
        _, out = self.run_cli("--agent", "bogus")
        self.assertIn("detected", out["error"])


class TestDoctor(DetectTest):
    def findings(self, out: dict[str, Any]) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for f in out["findings"]:
            found.setdefault(f["agents"][0], []).append(f["state"])
        return found

    def test_states_current_outdated_absent_foreign(self) -> None:
        self.run_cli("--agent", "claude-code,opencode")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["version"] = "0.0.1"
        stamp.write_text(json.dumps(data))
        foreign = self.home / ".gemini" / "config" / "skills" / "cicadas"
        foreign.mkdir(parents=True)
        code, out = self.run_cli("--doctor", "--agent", "claude-code,opencode,antigravity,agents-shared")
        self.assertEqual(code, 0)
        got = self.findings(out)
        self.assertEqual(got["claude-code"], ["outdated"])
        self.assertEqual(got["opencode"], ["current"])
        self.assertEqual(got["antigravity"], ["foreign"])
        self.assertEqual(got["agents-shared"], ["absent"])
        self.assertEqual(out["problems"], 2)

    def test_outdated_finding_carries_the_fix_command(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["tree_hash"] = "changed"
        stamp.write_text(json.dumps(data))
        _, out = self.run_cli("--doctor", "--agent", "claude-code")
        self.assertEqual(out["findings"][0]["fix"], "cicadas install-skill --agent claude-code --update")
        self.assertIn("content or source location has changed", out["findings"][0]["detail"])

    def test_link_to_source_is_current(self) -> None:
        self.run_cli("--agent", "claude-code", "--link")
        _, out = self.run_cli("--doctor", "--agent", "claude-code")
        self.assertEqual(out["findings"][0]["state"], "current")

    def test_strict_exit_codes(self) -> None:
        self.run_cli("--agent", "claude-code")
        self.assertEqual(self.run_cli("--doctor", "--strict", "--agent", "claude-code")[0], 0)
        (self.claude / sk.STAMP_NAME).write_text(json.dumps({"version": "0.0.1"}))
        self.assertEqual(self.run_cli("--doctor", "--agent", "claude-code")[0], 0)
        code, out = self.run_cli("--doctor", "--strict", "--agent", "claude-code")
        self.assertEqual((code, out["ok"]), (2, False))

    def test_absent_is_not_a_problem_under_strict(self) -> None:
        code, out = self.run_cli("--doctor", "--strict")
        self.assertEqual((code, out["problems"]), (0, 0))

    def test_default_selection_is_every_supported_agent(self) -> None:
        _, out = self.run_cli("--doctor")
        served = {a for f in out["findings"] for a in f["agents"]}
        self.assertEqual(served, set(hr.supported_names()))

    def test_project_install_shadows_a_different_user_install(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["version"] = "0.0.1"
        data["tree_hash"] = "old"
        stamp.write_text(json.dumps(data))
        self.run_cli("--agent", "claude-code", "--project")
        _, out = self.run_cli("--doctor", "--project", "--agent", "claude-code")
        states = [f["state"] for f in out["findings"]]
        self.assertEqual(states, ["current", "shadowed"])
        shadow = out["findings"][1]
        self.assertIn(str(self.cwd / ".claude" / "skills" / "cicadas"), shadow["detail"])
        self.assertIn(str(self.claude), shadow["detail"])
        self.assertEqual(self.run_cli("--doctor", "--strict", "--project", "--agent", "claude-code")[0], 2)

    def test_identical_project_and_user_installs_do_not_shadow(self) -> None:
        self.run_cli("--agent", "claude-code")
        self.run_cli("--agent", "claude-code", "--project")
        _, out = self.run_cli("--doctor", "--project", "--agent", "claude-code")
        self.assertEqual([f["state"] for f in out["findings"]], ["current"])

    def test_legacy_codex_dir_and_cursor_rule_are_reported(self) -> None:
        self.run_cli("--agent", "codex", "--dest", str(self.home / ".codex" / "skills"))
        rule = self.cwd / ".cursor" / "rules" / "cicadas.mdc"
        rule.parent.mkdir(parents=True)
        rule.write_text((sk.SOURCE_DIR / "SKILL.md").read_text())
        _, out = self.run_cli("--doctor")
        legacy = [f for f in out["findings"] if f["state"] == "legacy"]
        self.assertEqual({f["agents"][0] for f in legacy}, {"codex", "cursor"})
        self.assertIn("--uninstall --legacy", legacy[0]["fix"])

    def test_foreign_files_at_legacy_paths_are_reported_as_foreign(self) -> None:
        mine = self.home / ".codex" / "skills" / "cicadas"
        mine.mkdir(parents=True)
        rule = self.cwd / ".cursor" / "rules" / "cicadas.mdc"
        rule.parent.mkdir(parents=True)
        rule.write_text("---\ndescription: my own rule\n---\n")
        _, out = self.run_cli("--doctor")
        self.assertEqual(
            {(f["agents"][0], f["state"]) for f in out["findings"] if f["state"] in ("legacy", "foreign")},
            {("codex", "foreign"), ("cursor", "foreign")},
        )

    def test_codex_home_legacy_location_is_checked(self) -> None:
        self.env["CODEX_HOME"] = str(self.home / "elsewhere")
        self.run_cli("--agent", "codex", "--dest", str(self.home / "elsewhere" / "skills"))
        _, out = self.run_cli("--doctor", "--agent", "codex")
        self.assertIn("legacy", [f["state"] for f in out["findings"]])

    def test_doctor_never_writes(self) -> None:
        self.run_cli("--agent", "claude-code,codex")
        self.run_cli("--agent", "codex", "--dest", str(self.home / ".codex" / "skills"))
        (self.home / ".gemini").mkdir()
        before = (snapshot(self.home), snapshot(self.cwd))
        self.run_cli("--doctor")
        self.run_cli("--doctor", "--project", "--strict")
        self.run_cli("--detect")
        self.assertEqual(before, (snapshot(self.home), snapshot(self.cwd)))

    def test_doctor_combined_with_uninstall_is_rejected(self) -> None:
        code, out = self.run_cli("--doctor", "--uninstall")
        self.assertEqual(code, 1)
        self.assertIn("cannot be combined", out["error"])

    def test_strict_needs_doctor(self) -> None:
        self.assertEqual(self.run_cli("--agent", "claude-code", "--strict")[0], 1)


class TestUninstallLegacy(InstallTest):
    def old_codex(self) -> Path:
        self.run_cli("--agent", "codex", "--dest", str(self.home / ".codex" / "skills"))
        return self.home / ".codex" / "skills" / "cicadas"

    def old_rule(self, text: str) -> Path:
        rule = self.cwd / ".cursor" / "rules" / "cicadas.mdc"
        rule.parent.mkdir(parents=True, exist_ok=True)
        rule.write_text(text)
        return rule

    def test_removes_only_owned_legacy_paths(self) -> None:
        old = self.old_codex()
        rule = self.old_rule((sk.SOURCE_DIR / "SKILL.md").read_text())
        code, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex,cursor")
        self.assertEqual(code, 0)
        self.assertEqual({r["action"] for r in out["results"]}, {"removed"})
        self.assertFalse(old.exists())
        self.assertFalse(rule.exists())

    def test_unremovable_legacy_path_is_reported_not_raised(self) -> None:
        old = self.old_codex()
        parent = old.parent
        parent.chmod(0o500)  # the install cannot be unlinked from a read-only parent
        self.addCleanup(parent.chmod, 0o700)
        code, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertEqual([r["action"] for r in out["results"]], ["failed"])
        self.assertTrue(old.exists())

    def test_legacy_rejects_flags_it_would_ignore(self) -> None:
        for flag in ("--project", "--link", "--update", "--force"):
            code, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex", flag)
            self.assertEqual(code, 1, flag)
            self.assertIn(flag, out["error"])
        code, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex", "--dest", str(self.home / "x"))
        self.assertEqual(code, 1)
        self.assertIn("--dest", out["error"])

    def test_foreign_rule_is_skipped(self) -> None:
        rule = self.old_rule("---\ndescription: mine\n---\n")
        _, out = self.run_cli("--uninstall", "--legacy", "--agent", "cursor")
        self.assertEqual([r["action"] for r in out["results"]], ["skipped"])
        self.assertTrue(rule.exists())

    def test_foreign_directory_is_skipped(self) -> None:
        foreign = self.home / ".codex" / "skills" / "cicadas"
        foreign.mkdir(parents=True)
        (foreign / "x").write_text("keep")
        _, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertEqual([r["action"] for r in out["results"]], ["skipped"])
        self.assertTrue((foreign / "x").exists())

    def test_current_install_is_untouched(self) -> None:
        self.run_cli("--agent", "codex")
        self.old_codex()
        self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertTrue((self.home / ".agents" / "skills" / "cicadas" / "SKILL.md").exists())

    def test_dry_run_removes_nothing(self) -> None:
        old = self.old_codex()
        _, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex", "--dry-run")
        self.assertEqual([r["action"] for r in out["results"]], ["would-be-removed"])
        self.assertTrue(old.exists())

    def test_nothing_to_remove_is_reported(self) -> None:
        code, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertEqual((code, out["results"]), (0, []))
        self.assertIn("no legacy locations found", out["notes"])

    def test_codex_home_legacy_is_removed(self) -> None:
        self.env["CODEX_HOME"] = str(self.home / "elsewhere")
        self.run_cli("--agent", "codex", "--dest", str(self.home / "elsewhere" / "skills"))
        self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertFalse((self.home / "elsewhere" / "skills" / "cicadas").exists())

    def test_legacy_needs_uninstall(self) -> None:
        code, out = self.run_cli("--agent", "codex", "--legacy")
        self.assertEqual(code, 1)
        self.assertIn("--legacy only applies to --uninstall", out["error"])

    def test_agent_is_required_for_install(self) -> None:
        code, out = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("--agent is required", out["error"])


class TestCompanions(InstallTest):
    companions = sk.COMPANION_SKILLS
    NAME: str = "cicadas-pr-prep"

    @property
    def companion(self) -> Path:
        return self.claude.parent / self.NAME

    def by_skill(self, out: dict[str, Any], key: str = "action") -> dict[str, str]:
        return {r["skill"]: r[key] for r in out.get("results") or out["findings"]}

    def install(self, *extra: str) -> dict[str, str]:
        code, out = self.run_cli("--agent", "claude-code", *extra)
        self.assertEqual(code, 0, out)
        return self.by_skill(out)

    def doctor(self, *extra: str) -> tuple[int, dict[str, dict[str, Any]]]:
        code, out = self.run_cli("--doctor", "--agent", "claude-code", *extra)
        return code, {f["skill"]: f for f in out["findings"]}

    def foreign(self, path: Path) -> Path:
        path.mkdir(parents=True)
        (path / "mine.txt").write_text("keep")
        return path / "mine.txt"

    def validate(self, path: Path) -> None:
        r = subprocess.run([sys.executable, str(CLI), "validate-skill", str(path)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_names_match_the_folders_on_disk(self) -> None:
        folders = {p.name for p in (sk.SOURCE_DIR / "companions").iterdir() if (p / "SKILL.md").is_file()}
        self.assertEqual(set(sk.COMPANION_SKILLS), folders)

    def test_install_places_both_and_uninstall_removes_both(self) -> None:
        self.assertEqual(self.install(), {"cicadas": "installed", self.NAME: "installed"})
        self.assertFalse((self.claude / "companions").exists())
        self.assertTrue((self.companion / "scripts" / "pr_prep.py").is_file())
        self.validate(self.claude)
        self.validate(self.companion)
        self.assertEqual(self.install(), {"cicadas": "unchanged", self.NAME: "unchanged"})
        self.assertEqual(self.install("--uninstall"), {"cicadas": "removed", self.NAME: "removed"})
        self.assertEqual(list(self.claude.parent.iterdir()), [])

    def test_main_row_comes_first_in_every_folder(self) -> None:
        _, out = self.run_cli("--agent", "claude-code,codex", "--dry-run")
        self.assertEqual([r["skill"] for r in out["results"]], ["cicadas", self.NAME] * 2)
        self.assertEqual([r["agent"] for r in out["results"]], ["claude-code"] * 2 + ["codex"] * 2)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_main_only_install_gains_the_companion(self) -> None:
        for extra in ((), ("--update",)):
            with self.subTest(extra):
                self.install()
                shutil.rmtree(self.companion)
                code, found = self.doctor("--strict")
                self.assertEqual((code, found["cicadas"]["state"], found[self.NAME]["state"]), (2, "current", "missing"))
                self.assertEqual(found[self.NAME]["fix"], "cicadas install-skill --agent claude-code --update")
                self.assertEqual(self.install(*extra), {"cicadas": "unchanged", self.NAME: "installed"})
                self.assertEqual(self.doctor("--strict")[0], 0)

    def test_project_scope(self) -> None:
        self.install("--project")
        shutil.rmtree(self.cwd / ".claude" / "skills" / self.NAME)
        self.assertEqual(self.doctor("--project")[1][self.NAME]["fix"], "cicadas install-skill --agent claude-code --project --update")

    def test_companion_edit_does_not_outdate_the_main_skill(self) -> None:
        self.install()
        stamp = self.companion / sk.STAMP_NAME
        stamp.write_text(json.dumps({**json.loads(stamp.read_text()), "tree_hash": "old"}))
        self.assertEqual({k: f["state"] for k, f in self.doctor()[1].items()}, {"cicadas": "current", self.NAME: "outdated"})
        self.assertEqual(self.install("--update"), {"cicadas": "unchanged", self.NAME: "updated"})

    def test_nothing_installed_shows_only_the_main_row(self) -> None:
        self.assertEqual({k: f["state"] for k, f in self.doctor()[1].items()}, {"cicadas": "absent"})

    def test_foreign_companion_stays_on_update_and_uninstall(self) -> None:
        mine = self.foreign(self.companion)
        self.assertEqual(self.install("--update")[self.NAME], "skipped")
        self.assertEqual(self.install("--uninstall"), {"cicadas": "removed", self.NAME: "skipped"})
        self.assertTrue(mine.exists())

    def test_plain_force_never_replaces_a_foreign_companion(self) -> None:
        mine = self.foreign(self.companion)
        self.foreign(self.claude)
        _, out = self.run_cli("--agent", "claude-code", "--force")
        self.assertEqual(self.by_skill(out), {"cicadas": "replaced", self.NAME: "skipped"})
        self.assertIn(f"--force {self.NAME}", self.by_skill(out, "reason")[self.NAME])
        self.assertTrue(mine.exists())
        self.assertEqual(self.install("--force")[self.NAME], "skipped")  # the main skill no longer needs it

    def test_naming_the_companion_replaces_only_that_folder(self) -> None:
        theirs = self.foreign(self.companion)
        mine = self.foreign(self.claude)
        fix = self.doctor()[1][self.NAME]["fix"]
        self.assertIn(f"--force {self.NAME} (replaces what is there)", fix)
        self.assertEqual(self.install("--force", self.NAME), {"cicadas": "skipped", self.NAME: "replaced"})
        self.assertEqual((mine.exists(), theirs.exists()), (True, False))
        self.assertEqual(self.install("--force", f"cicadas,{self.NAME}")["cicadas"], "replaced")

    def test_force_rejects_an_unknown_name_before_writing(self) -> None:
        code, out = self.run_cli("--agent", "claude-code", "--force", "nope")
        self.assertEqual(code, 1)
        self.assertIn(self.NAME, out["error"])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_link_mode(self) -> None:
        self.install("--link")
        self.assertEqual(self.companion.resolve(), sk.SOURCE_DIR / "companions" / self.NAME)
        self.assertEqual(self.doctor()[1][self.NAME]["state"], "current")
        self.assertEqual(self.install("--force"), {"cicadas": "replaced", self.NAME: "replaced"})  # links Cicadas made become copies
        self.assertFalse(self.companion.is_symlink())
        self.install("--uninstall")
        self.install("--link")
        self.assertEqual(self.install("--uninstall"), {"cicadas": "removed", self.NAME: "removed"})

    def test_dest(self) -> None:
        self.install("--dest", str(self.cwd / "skills"))
        self.assertEqual({p.name for p in (self.cwd / "skills").iterdir()}, {"cicadas", self.NAME})

    def test_shadow_check_compares_the_same_skill(self) -> None:
        self.install()
        self.install("--project")
        stamp = self.companion / sk.STAMP_NAME
        stamp.write_text(json.dumps({"version": "0.0.1", "tree_hash": "old"}))
        _, out = self.run_cli("--doctor", "--project", "--agent", "claude-code")
        got = [(f["skill"], f["state"]) for f in out["findings"]]
        self.assertEqual(got, [("cicadas", "current"), (self.NAME, "current"), (self.NAME, "shadowed")])

    def test_legacy_locations_cover_the_companion(self) -> None:
        # install.sh links both skills into ~/.codex/skills, or $CODEX_HOME/skills
        self.env["CODEX_HOME"] = str(self.home / "elsewhere")
        for old in (self.home / ".codex" / "skills", self.home / "elsewhere" / "skills"):
            old.mkdir(parents=True)
            (old / "cicadas").symlink_to(sk.SOURCE_DIR)
            (old / self.NAME).symlink_to(sk.SOURCE_DIR / "companions" / self.NAME)
        _, out = self.run_cli("--doctor", "--agent", "codex")
        legacy = [f["skill"] for f in out["findings"] if f["state"] == "legacy"]
        self.assertEqual(sorted(legacy), ["cicadas"] * 2 + [self.NAME] * 2)
        _, out = self.run_cli("--uninstall", "--legacy", "--agent", "codex")
        self.assertEqual([r["action"] for r in out["results"]], ["removed"] * 4)
        self.assertEqual(list((self.home / ".codex" / "skills").iterdir()), [])

    def test_foreign_companion_at_a_legacy_location_stays(self) -> None:
        mine = self.foreign(self.home / ".codex" / "skills" / self.NAME)
        self.assertEqual(self.by_skill(self.run_cli("--uninstall", "--legacy", "--agent", "codex")[1]), {self.NAME: "skipped"})
        self.assertTrue(mine.exists())

    def from_copy(self, *argv: str) -> dict[str, Any]:
        """Run the installer that is inside the installed main skill, which has no companion sources."""
        env = {**os.environ, "HOME": str(self.home)}
        script = self.claude / "scripts" / "cicadas.py"
        r = subprocess.run([sys.executable, str(script), "install-skill", *argv, "--json"], capture_output=True, text=True, env=env, cwd=self.cwd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_running_from_an_installed_copy(self) -> None:
        self.install()
        out = self.from_copy("--agent", "opencode")
        self.assertEqual(self.by_skill(out), {"cicadas": "installed"})
        self.assertTrue(any("does not include" in n and self.NAME in n for n in out["notes"]))
        missing = self.from_copy("--doctor", "--agent", "opencode")["findings"][1]
        self.assertEqual((missing["skill"], missing["state"]), (self.NAME, "missing"))
        self.assertIn("from the Cicadas package or a checkout", missing["fix"])
        # without its source, an installed companion is judged by version alone
        self.assertEqual(self.from_copy("--doctor", "--agent", "claude-code")["findings"][1]["state"], "current")
        self.assertEqual(self.by_skill(self.from_copy("--agent", "claude-code", "--uninstall")), {"cicadas": "removed", self.NAME: "removed"})
        self.assertEqual(list(self.claude.parent.iterdir()), [])

    def test_a_second_companion_needs_only_a_folder_and_a_name(self) -> None:
        source = self.cwd / "source"
        shutil.copytree(sk.SOURCE_DIR, source, ignore=shutil.ignore_patterns("__pycache__"))
        extra = source / "companions" / "cicadas-demo"
        extra.mkdir()
        (extra / "SKILL.md").write_text("---\nname: cicadas-demo\ndescription: Demo.\n---\n")
        both = (self.NAME, "cicadas-demo")
        with mock.patch.object(sk, "SOURCE_DIR", source), mock.patch.object(sk, "COMPANION_SKILLS", both):
            demo = self.claude.parent / "cicadas-demo"
            self.assertEqual(self.install()["cicadas-demo"], "installed")
            self.validate(demo)
            (extra / "SKILL.md").write_text("---\nname: cicadas-demo\ndescription: Demo two.\n---\n")
            self.assertEqual(self.doctor()[1]["cicadas-demo"]["state"], "outdated")
            self.assertEqual(self.install("--update"), {"cicadas": "unchanged", self.NAME: "unchanged", "cicadas-demo": "updated"})
            shutil.rmtree(demo)
            self.assertEqual(self.doctor()[1]["cicadas-demo"]["state"], "missing")
            self.install()
            self.assertEqual(set(self.install("--uninstall").values()), {"removed"})

    def test_detect_is_unchanged(self) -> None:
        (self.home / ".claude").mkdir()
        self.assertEqual([d["agent"] for d in self.run_cli("--detect")[1]["detected"]], ["claude-code"])


class TestPrPrepPointer(unittest.TestCase):
    """The instructions point to the companion before each PR step; open-pr itself does not know it."""

    SKILL: str = "\n".join(
        p.read_text() for p in [REPO / "src" / "cicadas" / "SKILL.md", *sorted((REPO / "src" / "cicadas" / "operations").glob("*.md"))]
    )
    TITLE: str = "Before Opening a PR"

    def test_section_says_how_to_find_the_skill(self) -> None:
        section = self.SKILL.split(f"### {self.TITLE}", 1)[1].split("\n### ", 1)[0]
        for needle in ("`cicadas-pr-prep`", "{cicadas-dir}/companions/cicadas-pr-prep/SKILL.md", "continue without it", "advice"):
            self.assertIn(needle, section)

    def test_every_pr_step_refers_to_it(self) -> None:
        steps = [n for n in self.SKILL.splitlines() if ("open-pr" in n or "**Open PR**" in n) and not n.startswith(("|", "│", ">"))]
        steps = [n for n in steps if n[:1].isdigit() or n.startswith("- ")]
        # Four steps: approved change C4 merged the Inner Loop "Open PR" step into Guardrail 7 and removal R5 dropped its block.
        self.assertEqual(len(steps), 4, steps)
        for step in steps:
            self.assertIn(self.TITLE, step)
        text = (REPO / "src" / "cicadas" / "implementation.md").read_text()
        rules = text.split("## 4b.", 1)[1].split("\n## ", 1)[0]
        self.assertLess(rules.index("cicadas-pr-prep"), rules.index("Run `open_pr.py`"))

    def test_open_pr_has_no_reference(self) -> None:
        self.assertNotIn("pr-prep", (REPO / "src" / "cicadas" / "scripts" / "open_pr.py").read_text())


class TestDocsMatchRegistry(unittest.TestCase):
    def readme_rows(self) -> dict[str, str]:
        """Agent name to status from the README's Supported agent harnesses table."""
        text = (REPO / "README.md").read_text()
        section = text.split("## Supported agent harnesses", 1)[1].split("\n## ", 1)[0]
        rows: dict[str, str] = {}
        for line in section.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("| `") and len(cells) >= 4:
                rows[cells[0].strip("`")] = cells[3]
        return rows

    def test_every_registry_entry_is_documented_with_its_status(self) -> None:
        rows = self.readme_rows()
        self.assertEqual(set(rows), set(hr.all_names()))
        for h in hr.REGISTRY:
            self.assertEqual(rows[h.name], h.status, h.name)

    def test_supported_names_match_exactly(self) -> None:
        supported = {n for n, s in self.readme_rows().items() if s == hr.SUPPORTED}
        self.assertEqual(supported, set(hr.supported_names()))

    def test_readme_paths_match_registry(self) -> None:
        text = (REPO / "README.md").read_text()
        for h in hr.REGISTRY:
            if h.user_dir and h.user_base == "home":
                self.assertIn(f"`~/{h.user_dir}/cicadas`", text, h.name)
            if h.project_dir:
                self.assertIn(f"`{h.project_dir}/cicadas`", text, h.name)

    def test_release_notes_name_the_corrected_paths(self) -> None:
        notes = (REPO / "release-notes.md").read_text().split("\n## v", 1)[0]
        for needle in ("~/.agents/skills", ".cursor/skills/cicadas", "~/.gemini/config/skills", "--doctor", "--uninstall --legacy"):
            self.assertIn(needle, notes)

    def test_every_flag_is_documented_in_the_readme(self) -> None:
        text = (REPO / "README.md").read_text()
        for flag in ("--project", "--detect", "--doctor", "--strict", "--uninstall --legacy", "--agent detected", "--agent all"):
            self.assertIn(flag, text)


class TestSubprocess(InstallTest):
    def test_cli_json_and_idempotence(self) -> None:
        env = {**os.environ, "HOME": str(self.home)}
        for expected in ("installed", "unchanged"):
            r = subprocess.run(
                [sys.executable, str(CLI), "install-skill", "--agent", "claude-code,codex", "--json"], capture_output=True, text=True, env=env
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            self.assertEqual({x["action"] for x in out["results"]}, {expected})
        r = subprocess.run([sys.executable, str(CLI), "install-skill", "--agent", "bogus"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("claude-code", r.stderr)

    def test_cli_doctor_text_and_strict_exit(self) -> None:
        env = {**os.environ, "HOME": str(self.home), "PATH": ""}
        base = [sys.executable, str(CLI), "install-skill"]
        subprocess.run([*base, "--agent", "claude-code"], capture_output=True, text=True, env=env, check=True)
        r = subprocess.run([*base, "--doctor", "--agent", "claude-code"], capture_output=True, text=True, env=env, cwd=self.cwd)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude-code: current", r.stdout)
        (self.claude / sk.STAMP_NAME).write_text(json.dumps({"version": "0.0.1"}))
        r = subprocess.run([*base, "--doctor", "--strict", "--agent", "claude-code"], capture_output=True, text=True, env=env, cwd=self.cwd)
        self.assertEqual(r.returncode, 2)
        self.assertIn("fix: cicadas install-skill --agent claude-code --update", r.stdout)

    def test_cli_detect_json(self) -> None:
        (self.home / ".claude").mkdir()
        env = {**os.environ, "HOME": str(self.home), "PATH": ""}
        r = subprocess.run([sys.executable, str(CLI), "install-skill", "--detect", "--json"], capture_output=True, text=True, env=env, cwd=self.cwd)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([d["agent"] for d in json.loads(r.stdout)["detected"]], ["claude-code"])


if __name__ == "__main__":
    unittest.main()
