# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Tests for `cicadas.py report`: real folders and real git repositories."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

import report_evidence as ev
from base import CicadasTest
from report import page as render_page
from report import render
from report_view import make_view

REPO: Path = Path(__file__).resolve().parent.parent
SCRIPTS_DIR: Path = REPO / "src" / "cicadas" / "scripts"
KICKOFF: str = "2026-01-10T00:00:00+00:00"
ARCHIVED: str = "20260120-000000"


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        for key, value in attrs:
            if key in ("href", "src") and value is not None:
                self.hrefs.append(value)


def parse_page(page: str) -> _Links:
    parser = _Links()
    parser.feed(page)
    return parser


def assert_links_resolve(case: unittest.TestCase, output: Path) -> list[str]:
    links: list[str] = parse_page(output.read_text(encoding="utf-8")).hrefs
    for href in links:
        if href.startswith("https://") or href.startswith("#"):
            continue
        case.assertTrue(os.path.exists(os.path.join(str(output.parent), unquote(href.split("#", 1)[0]))), href)  # a literal # in a path is quoted
    return links


class ReportCase(CicadasTest):
    def git(self, *args: str, date: str | None = None) -> str:
        env: dict[str, str] = dict(os.environ)
        if date:
            env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"] = date
        return subprocess.run(["git", *args], cwd=self.root, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message: str, date: str, *paths: str) -> None:
        self.git("add", "-A", *paths)
        self.git("commit", "-q", "--allow-empty", "-m", message, date=date)

    def merge(self, branch: str, into: str, subject: str, date: str, file: str | None = None) -> None:
        """Commit on `branch` (created from `into` if absent) and merge it back with a merge commit."""
        self.git("checkout", "-q", into)
        if not self.git("branch", "--list", branch):
            self.git("checkout", "-q", "-b", branch)
            name: str = file or f"f-{abs(hash((branch, date)))}.txt"
            (self.root / name).write_text(date)
            self.commit(f"work on {branch}", date, name)
        self.git("checkout", "-q", into)
        self.git("merge", "-q", "--no-ff", "-m", subject, branch, date=date)

    def write(self, rel: str, files: dict[str, str]) -> Path:
        folder: Path = self.cicadas_dir / rel
        folder.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8")
        return folder

    def archive_folder(
        self, name: str, files: dict[str, str], stamp: str = ARCHIVED, created: str | None = KICKOFF, branches: tuple[str, ...] = ()
    ) -> Path:
        meta: dict = {
            "name": name,
            "timestamp": stamp,
            "registry_entry": {"intent": "x"},
            "associated_branches": {b: {"initiative": name} for b in branches},
        }
        if created:
            meta["registry_entry"]["created_at"] = created
        return self.write(f"archive/{stamp}-{name}", {**files, ".cicadas_metadata.json": json.dumps(meta)})

    def register(self, name: str, created: str = KICKOFF) -> None:
        (self.cicadas_dir / "registry.json").write_text(json.dumps({"initiatives": {name: {"intent": "x", "created_at": created}}, "branches": {}}))

    def build(self, name: str) -> ev.Build:
        build = ev.load(name, self.root)
        assert build is not None
        return build

    def gates(self, name: str) -> dict[str, ev.Result]:
        return {r.id: r for r in ev.evaluate_gates(self.build(name))}

    def states(self, name: str) -> dict[str, str]:
        return {k: r.state for k, r in self.gates(name).items()}

    def stages(self, name: str) -> dict[str, str]:
        build = self.build(name)
        return {r.label: r.state for r in ev.evaluate_stages(build, ev.evaluate_gates(build))}

    def page(self, name: str, output: Path | None = None) -> str:
        build = self.build(name)
        return render_page(build, output or build.folder / "report.html", self.root)

    def cli(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, str(SCRIPTS_DIR / "cicadas.py"), "report", *args], cwd=self.root, capture_output=True, text=True)


def tasks_md(**sections: list[str]) -> str:
    """Build tasks.md; a section key `feat_a` becomes `## Partition: feat/a`."""
    out: list[str] = ["# Tasks", ""]
    for key, lines in sections.items():
        title: str = "Initiative Boundary" if key == "boundary" else f"Partition: {key.replace('_', '/', 1)}"
        out += [f"## {title}", "", *lines, ""]
    return "\n".join(out)


ALL_GATE_LINES: list[str] = [
    "- [x] Run the full suite and ruff <!-- id: 1 -->",
    "- [x] Run Code Review on the branch",
    "- [x] Security review",
    "- [x] Check requirement alignment",
    "- [x] Run QA testing",
    "- [x] Reflect: update specs",
    "- [x] Run the update-docs skill",
    "- [x] Manual verification",
    "- [x] Update canon and archive",
]


class TestFolderLookup(ReportCase):
    def test_active_draft_archive_and_unknown(self):
        self.write("drafts/d", {"tasks.md": "- [ ] x"})
        self.write("active/a", {"tasks.md": "- [ ] x"})
        self.archive_folder("z", {"tasks.md": "- [ ] x"})
        self.assertEqual(self.build("a").location, "active")
        self.assertEqual(self.build("d").location, "draft")
        self.assertEqual(self.build("z").location, "archive")
        self.assertIsNone(ev.load("nope", self.root))
        self.assertIsNone(ev.load("../active/a", self.root))

    def test_both_timestamp_forms_and_reused_name(self):
        self.write("archive/20260101000000-n", {"tasks.md": "old"})
        self.write("archive/20260201-000000-n", {"tasks.md": "new"})
        self.write("archive/20260301-000000-other-n", {"tasks.md": "other"})
        self.assertEqual(self.build("n").folder.name, "20260201-000000-n")
        older = self.build("20260101000000-n")
        self.assertEqual((older.name, older.folder.name), ("n", "20260101000000-n"))

    def test_events_only_active_leftover_does_not_hide_archive(self):
        self.archive_folder("n", {"tasks.md": "x"})
        self.write("active/n", {"events.jsonl": ""})
        self.assertEqual(self.build("n").location, "archive")

    def test_registered_active_wins(self):
        self.archive_folder("n", {"tasks.md": "x"})
        self.write("active/n", {"events.jsonl": ""})
        self.register("n")
        self.assertEqual(self.build("n").location, "active")


class TestLoad(ReportCase):
    def test_tweak_and_bug_tasks(self):
        self.write("active/t", {"tweaklet.md": "## Tasks\n- [x] Implement tweak"})
        self.write("active/b", {"buglet.md": "## Tasks\n- [ ] Implement fix"})
        t, b = self.build("t"), self.build("b")
        self.assertEqual((t.kind, t.final_branch, t.partitions, len(t.tasks)), ("tweak", "tweak/t", ("tweak/t",), 1))
        self.assertEqual((b.kind, b.final_branch, len(b.tasks)), ("bug", "fix/b", 1))

    def test_partitions_are_the_union(self):
        approach = "```yaml partitions\n- name: feat/a\n  modules: []\n  depends_on: []\n```"
        tasks = "## Partition 3: Title (`feat/b`)\n- [ ] x\n## Partition: Docs only\n- [ ] y"
        self.archive_folder("n", {"approach.md": approach, "tasks.md": tasks}, branches=("feat/c",))
        self.assertEqual(set(self.build("n").partitions), {"feat/a", "feat/b", "feat/c", "Partition: Docs only"})

    def test_commented_and_fenced_tasks_are_not_tasks(self):
        text = "- [x] real\n<!--\n- [x] Run the tests\n-->\n```\n- [x] Run lint\n```\n"
        self.write("active/n", {"tasks.md": text})
        self.assertEqual([t.text for t in self.build("n").tasks], ["real"])

    def test_bad_records_are_listed_and_never_raise(self):
        folder = self.write("active/n", {"lifecycle.json": "{nope", "events.jsonl": '[1]\nnot json\n{"type": 3, "timestamp": 4}\n'})
        (folder / "tasks.md").write_bytes(b"- [ ] caf\xff\n")
        (folder / "approach.md").write_text("```yaml partitions\n: : :\n```")
        (self.cicadas_dir / "registry.json").write_text("[1, 2]")
        (self.cicadas_dir / "index.json").write_text('{"entries": "x"}')
        records = {r.name: r for r in self.build("n").records}
        for name in ("lifecycle.json", "events.jsonl", "tasks.md", "registry.json", "index.json"):
            self.assertEqual(records[name].status, "malformed", name)
        self.assertIn("2 lines could not be read", records["events.jsonl"].note)
        self.assertEqual(records["review.md"].status, "missing")
        self.assertIn("lifecycle.json", self.page("n"))
        self.assertEqual(self.cli("n").returncode, 0)

    def test_outside_git(self):
        self.archive_folder("n", {"tasks.md": "- [ ] Open PR: initiative/n → main"})
        self.assertFalse(self.build("n").git.available)
        self.assertEqual(self.states("n")["final-pr"], "no record")
        self.assertEqual(self.stages("n")["Final PR"], "no record")
        self.assertIn("Git evidence is unavailable", self.page("n"))

    def test_origin_address_drops_credentials(self):
        self.init_git()
        cases = {
            "https://user:ghp_secret@github.com/o/r.git": "https://github.com/o/r",
            "git@github.com:o/r.git": "https://github.com/o/r",
            "ssh://git@github.com:22/o/r": "https://github.com/o/r",
            "/tmp/somewhere": None,
        }
        self.write("active/n", {"tasks.md": "x"})
        self.git("remote", "add", "origin", "x")
        for url, want in cases.items():
            self.git("remote", "set-url", "origin", url)
            self.assertEqual(self.build("n").git.web_url, want, url)


class TestTaskRule(unittest.TestCase):
    def ids(self, line: str) -> set[str]:
        return set(ev.leading_gates(line, ev.GATES))

    def test_every_gate_has_a_matching_line(self):
        expected = {
            "Run the full suite": {"tests"},
            "Run all tests.": {"tests"},
            "Run unit tests": {"tests"},
            "Run `uv run pytest` in full": {"tests"},
            "Run pytest": {"tests"},
            "Run ruff": {"lint"},
            "Run `ruff check src/ tests/`": {"lint"},
            "Run Code Review on the branch": {"code-review"},
            "Perform security review": {"security"},
            "Security review": {"security"},
            "Verify requirement alignment": {"alignment"},
            "Complete QA testing": {"qa"},
            "**Reflect**: update specs": {"reflect"},
            "Run Reflect": {"reflect"},
            "Run the update-docs skill, then the full suite": {"docs"},
            "Run update-docs": {"docs"},
            "Update documentation: `README.md`": {"docs"},
            "Update docs": {"docs"},
            "Manual verification on the maintainer's machine: x": {"manual"},
            "Run manual testing": {"manual"},
            "Update canon and archive on the initiative branch": {"canon"},
            "Synthesize canon on master; archive specs": {"canon"},
            "Run the full suite and ruff": {"tests", "lint"},
            "Run `uv run pytest` in full and `ruff check src/ tests/`; confirm": {"tests", "lint"},
            "Run `validate-skill`, the full unit suite and `ruff check src/ tests/`": {"tests", "lint"},
            "Run the full existing test suite and ruff on the merged branch (FR-6)": {"tests", "lint"},
            "Run tests: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/` — all pass": {"tests"},
            "Run full test suite (`python3 -m unittest discover -s tests/`) and confirm all pass": {"tests"},
            "Run the full suite (FR-2)": {"tests"},
            "Run the tests: `uv run pytest`": {"tests"},
        }
        for line, ids in expected.items():
            self.assertEqual(self.ids(line), ids, line)

    def test_mentioned_gates_are_not_evidence(self):
        for line, gate in (
            ("Reflect: update active specs, run the full suite and lint, and run Code Review", "tests"),
            ("Reflect: update active specs, run the full suite and lint, and run Code Review", "lint"),
            ("Reflect: update active specs, run the full suite and lint, and run Code Review", "code-review"),
            ("Merge feat/x into initiative/y after Code Review passes", "code-review"),
            ("Update `SKILL.md` to instruct agents to refresh front matter during emergence and Reflect", "reflect"),
            ("Run a final consistency pass across implementation, tests, and docs", "tests"),
            ("Run targeted tests and fix any regressions", "tests"),
            ("Run the relevant test suite and record results", "tests"),
            ("Run the tests in tests/test_x.py", "tests"),
            ("Run the tests on the new resolver", "tests"),
            ("Run `ruff check src/ tests/`", "tests"),
            ("Run pytest tests/test_x.py", "tests"),
            ("Run `uv run pytest -k foo`", "tests"),
            ("Run the tests/test_x.py", "tests"),
            ("Run the script; then run the tests", "tests"),
        ):
            self.assertNotIn(gate, self.ids(line), line)
        self.assertIn("reflect", self.ids("Reflect: update active specs, run the full suite and lint"))
        for line in (
            "Document the gates: tests, security review, QA testing and manual verification",
            "Run the script that lists tests, lint and code review",
        ):
            self.assertEqual(self.ids(line), set(), line)

    def test_limited_run_after_colon_or_brackets_is_not_the_full_suite(self):
        for line in (
            "Run tests: `pytest tests/test_x.py`",
            "Run the tests (tests/test_x.py)",
            "Run the tests (`uv run pytest tests/unit`)",
            "Run the tests: `pytest -k resolver`",
            "Run tests: `python3 -m unittest test_report`",
            'Run tests: `python3 -m unittest discover -s tests/ -p "test_x.py"`',
            "Run tests [resolver only]",
            "Run the tests — test_x.py",
            "Run the tests, `pytest tests/test_x.py`",
            "Run the full suite and ruff: `pytest src/pkg`",
            "Run the full suite (except the slow tests)",
            "Run tests: `pytest -m fast`",
            "Run tests: `python3 -m unittest discover -s tests/ -p 'test_report*'`",
        ):
            self.assertNotIn("tests", self.ids(line), line)


class TestAttention(ReportCase):
    def test_final_pr_task_is_covered_by_its_gate(self):
        self.write("active/n", {"tasks.md": "- [ ] Open PR: initiative/n -> main\n- [ ] Open PR: feat/a -> initiative/n"})
        self.assertEqual(self.page("n").count("Unfinished task:"), 1)

    def test_pending_items_are_not_repeated(self):
        self.init_git()
        self.archive_folder("n", {"tasks.md": "- [ ] Update canon and archive"})
        page = self.page("n")
        self.assertIn("Not known yet", page)
        self.assertNotIn("Unfinished task:", page)

    def test_null_registry_entry_is_not_malformed(self):
        folder = self.write("archive/20260101-000000-n", {"tasks.md": "x"})
        (folder / ".cicadas_metadata.json").write_text('{"registry_entry": null}')
        (self.cicadas_dir / "index.json").write_text('{"entries": null}')
        self.assertFalse([r for r in self.build("n").records if r.status == "malformed"])


class TestSkips(ReportCase):
    def test_skip_marker(self):
        lines = [
            "- [ ] Security review — skipped: docs-only change <!-- id: 1 -->",
            "- [ ] Run QA testing. Done when it passes. (FR-1) - skipped: no UI",
            "- [ ] Manual verification — skipped:",
        ]
        self.write("active/n", {"tasks.md": "\n".join(lines)})
        gates = self.gates("n")
        self.assertEqual(gates["security"].state, "skipped")
        self.assertIn("docs-only change", gates["security"].evidence[0].text)
        self.assertEqual(gates["qa"].state, "skipped")
        self.assertEqual(gates["manual"].state, "open")
        self.assertEqual(self.stages("n")["Emergence"], "done")


class TestCombine(ReportCase):
    def test_each_rule(self):
        cases = [
            ("", "no record"),
            ("- [ ] Security review", "open"),
            ("- [x] Security review\n- [ ] Security review", "open"),
            ("- [x] Security review\n- [ ] Security review — skipped: y", "skipped"),
            ("- [x] Security review", "done"),
        ]
        for i, (text, want) in enumerate(cases):
            self.write(f"active/c{i}", {"tasks.md": text})
            self.assertEqual(self.states(f"c{i}")["security"], want, text)

    def test_every_partition_must_be_covered(self):
        self.write("active/n", {"tasks.md": tasks_md(feat_a=["- [x] Run the tests"], feat_b=["- [ ] x"])})
        gate = self.gates("n")["tests"]
        self.assertEqual(gate.state, "open")
        self.assertIn("feat/b", " ".join(e.text for e in gate.evidence))

    def test_initiative_boundary_covers_the_build(self):
        self.write("active/n", {"tasks.md": tasks_md(feat_a=["- [ ] x"], boundary=["- [x] Run the tests"])})
        self.assertEqual(self.states("n")["tests"], "done")

    def test_one_partition_run_is_not_full_coverage(self):
        for name in ("partition-acceptance", "skill-builder"):
            source = next((REPO / ".cicadas" / "archive").glob(f"*-{name}"))
            shutil.copytree(source, self.cicadas_dir / "archive" / source.name)
            self.assertEqual(self.states(name)["tests"], "open", name)
        self.write("active/n", {"tasks.md": "## feat/a\n- [ ] x\n## Cleanup\n- [x] Run the tests"})
        self.assertEqual(self.states("n")["tests"], "open")


class TestReview(ReportCase):
    def review(self, heading: str, verdict: str = "PASS", tasks: str | None = None) -> str:
        text = tasks or tasks_md(feat_a=["- [ ] x"], feat_b=["- [ ] y"])
        self.write("active/n", {"tasks.md": text, "review.md": f"## Code Review: {heading}\n\n**Verdict: {verdict}**\n"})
        return self.states("n")["code-review"]

    def test_heading_forms(self):
        self.assertEqual(self.review("feat/a, feat/b (partitions 1-2)"), "done")
        self.assertEqual(self.review("a, b"), "done")
        self.assertEqual(self.review("initiative/n", "PASS WITH NOTES"), "done")
        self.assertEqual(self.review("feat/a"), "open")
        self.assertEqual(self.review("something else"), "open")

    def test_block_beats_checked_task(self):
        tasks = tasks_md(feat_a=["- [x] Run Code Review"])
        self.assertEqual(self.review("feat/a", "BLOCK", tasks), "open")

    def test_unreadable_verdict_is_open(self):
        tasks = tasks_md(feat_a=["- [x] Run Code Review"])
        self.assertEqual(self.review("feat/a", "MAYBE", tasks), "open")

    def test_unit_build_with_unknown_heading_is_open(self):
        self.assertEqual(self.review("clarify-intake", tasks="- [ ] x"), "open")


class TestGitGates(ReportCase):
    """Canon commit and final PR, against real merge commits."""

    def setUp(self):
        super().setUp()
        self.init_git()
        self.git("remote", "add", "origin", "https://github.com/o/r.git")

    def archived_on_branch(
        self,
        name: str = "n",
        stamp: str = ARCHIVED,
        canon: str | None = "tech-overview.md",
        tasks: str = "- [ ] Open PR: initiative/n → main",
        created: str | None = KICKOFF,
        pr: int | None = 7,
        when: str = "2026-01-20T00:00:00+00:00",
        lifecycle: str | None = None,
    ) -> None:
        branch = f"initiative/{name}"
        self.git("checkout", "-q", "main")
        self.git("checkout", "-q", "-B", branch)
        files = {"tasks.md": tasks}
        if lifecycle:
            files["lifecycle.json"] = lifecycle
        self.archive_folder(name, files, stamp=stamp, created=created)
        if canon:
            (self.cicadas_dir / "canon" / canon).write_text(stamp)
        self.commit("archive", when, ".cicadas")
        if pr:
            self.merge(branch, "main", f"Merge pull request #{pr} from o/{branch}", when)

    def test_pr_that_brought_the_archive_is_done_and_linked(self):
        self.archived_on_branch()
        gates = self.gates("n")
        self.assertEqual((gates["canon"].state, gates["final-pr"].state), ("done", "done"))
        self.assertIn('href="https://github.com/o/r/pull/7"', self.page("n"))

    def test_pr_merged_before_archive_is_dated(self):
        self.merge("initiative/n", "main", "Merge pull request #3 from o/initiative/n", "2026-01-15T00:00:00+00:00")
        self.archive_folder("n", {"tasks.md": "x"})
        self.commit("archive", "2026-01-20T00:00:00+00:00", ".cicadas")
        self.assertEqual(self.states("n")["final-pr"], "done")
        self.assertIn("/pull/3", self.page("n"))

    def test_checked_open_pr_task_with_folder_on_default(self):
        self.archive_folder("n", {"tasks.md": "- [x] Open PR: initiative/n -> main"})
        self.commit("archive", "2026-01-20T00:00:00+00:00", ".cicadas")
        self.assertEqual(self.states("n")["final-pr"], "done")

    def test_boundary_disabled_is_skipped(self):
        self.archive_folder("n", {"tasks.md": "x", "lifecycle.json": '{"pr_boundaries": {"initiatives": false}}'})
        self.commit("archive", "2026-01-20T00:00:00+00:00", ".cicadas")
        self.assertEqual(self.states("n")["final-pr"], "skipped")
        self.assertNotEqual(self.stages("n")["Final PR"], "current")

    def test_on_default_without_record(self):
        self.archive_folder("n", {"tasks.md": "- [ ] Open PR: initiative/n -> main"})
        self.commit("archive", "2026-01-20T00:00:00+00:00", ".cicadas")
        gate = self.gates("n")["final-pr"]
        self.assertEqual(gate.state, "no record")
        self.assertIn("On main, but no PR is recorded", gate.evidence[0].text)

    def test_not_on_default_is_open_and_pending(self):
        self.archived_on_branch(pr=None)
        gates = self.gates("n")
        self.assertEqual(gates["final-pr"].state, "open")
        self.assertTrue(gates["final-pr"].evidence[0].pending)
        self.assertEqual(self.stages("n")["Final PR"], "current")
        self.assertIn("Not known yet: final PR (not merged)", self.page("n"))

    def test_live_build_signals_are_open_never_pending(self):
        self.register("n")
        self.write("active/n", {"tasks.md": "- [ ] Open PR: initiative/n -> main"})
        gate = self.gates("n")["final-pr"]
        self.assertEqual(gate.state, "open")
        self.assertFalse(any(e.pending for g in self.gates("n").values() for e in g.evidence))

    def test_pr_opened_event_is_open(self):
        event = {"timestamp": KICKOFF, "type": "pr.opened", "branch": "initiative/n", "data": {}}
        self.register("n")
        self.write("active/n", {"tasks.md": "x", "events.jsonl": json.dumps(event)})
        self.assertEqual(self.states("n")["final-pr"], "open")

    def test_reused_name_ignores_earlier_pr(self):
        self.archived_on_branch(pr=1)
        # live build with the same name, kicked off after the earlier PR
        self.git("checkout", "-q", "main")
        self.register("n", created="2026-02-01T00:00:00+00:00")
        self.write("active/n", {"tasks.md": "x"})
        self.assertNotEqual(self.states("n")["final-pr"], "done")
        self.assertNotIn("/pull/1", self.page("n"))
        shutil.rmtree(self.cicadas_dir / "active" / "n")
        # an older build than the PR: nothing to link
        self.register("other")
        self.archive_folder("n", {"tasks.md": "x"}, stamp="20260105-000000", created="2026-01-01T00:00:00+00:00")
        self.commit("older", "2026-03-01T00:00:00+00:00", ".cicadas")
        self.assertNotIn("/pull/", self.page("20260105-000000-n"))
        # no kickoff date: only the merge that brought the archive can link
        self.archive_folder("n", {"tasks.md": "x"}, stamp="20260125-000000", created=None)
        self.commit("undated", "2026-03-02T00:00:00+00:00", ".cicadas")
        self.assertNotIn("/pull/", self.page("20260125-000000-n"))

    def test_uncommitted_archive_has_canon_pending(self):
        self.archive_folder("n", {"tasks.md": "x"})
        (self.cicadas_dir / "canon" / "a.md").write_text("uncommitted")
        gate = self.gates("n")["canon"]
        self.assertEqual(gate.state, "open")
        self.assertTrue(gate.evidence[0].pending)
        self.assertIn("canon commit (archive not committed)", self.page("n"))

    def test_generated_canon_file_is_not_synthesis(self):
        self.archived_on_branch(canon="repo-context.md", tasks="x")
        self.assertEqual(self.states("n")["canon"], "no record")

    def test_two_archives_in_one_commit_prove_nothing(self):
        for name in ("n", "m"):
            self.archive_folder(name, {"tasks.md": "x"})
        (self.cicadas_dir / "canon" / "a.md").write_text("x")
        self.commit("both", "2026-01-20T00:00:00+00:00", ".cicadas")
        self.assertEqual(self.states("n")["canon"], "no record")

    def test_significance_check(self):
        self.write("active/t", {"tweaklet.md": "- [x] Significance Check: canon update?"})
        self.assertEqual(self.states("t")["canon"], "no record")
        self.assertIn("Significance Check", self.page("t"))
        self.write("active/u", {"tweaklet.md": "- [ ] Significance Check — skipped: trivial"})
        self.assertEqual(self.states("u")["canon"], "skipped")


class TestStages(ReportCase):
    def test_partly_built_later_stages_not_reached(self):
        self.register("n")
        tasks = tasks_md(
            feat_a=["- [x] one"],
            feat_b=["- [x] two", "- [ ] three"],
            feat_c=["- [ ] four"],
            boundary=["- [ ] Update canon and archive", "- [ ] Open PR: initiative/n -> main", "- [ ] Run Code Review"],
        )
        self.write("active/n", {"tasks.md": tasks})
        stages = self.stages("n")
        self.assertEqual(
            [stages[k] for k in ("Emergence", "Kickoff", "feat/a", "feat/b", "feat/c")], ["done", "done", "done", "current", "not reached"]
        )
        for label in ("Merges", "Review", "Canon", "Final PR"):
            self.assertEqual(stages[label], "not reached", label)

    def test_next_stage_passes_over_skipped(self):
        self.register("n")
        self.write("active/n", {"tasks.md": tasks_md(feat_a=["- [ ] x — skipped: dropped"], feat_b=["- [ ] y"])})
        stages = self.stages("n")
        self.assertEqual((stages["feat/a"], stages["feat/b"]), ("skipped", "current"))

    def test_draft(self):
        self.write("drafts/n", {"tasks.md": tasks_md(feat_a=["- [ ] x"])})
        stages = self.stages("n")
        self.assertEqual((stages["Emergence"], stages["Kickoff"]), ("current", "not reached"))

    def test_archived_with_gaps(self):
        self.archive_folder("n", {"tasks.md": tasks_md(feat_a=["- [ ] x"], feat_b=["- [x] y", "- [ ] z"])})
        stages = self.stages("n")
        self.assertEqual((stages["feat/a"], stages["feat/b"], stages["Review"]), ("no record", "open", "no record"))

    def test_zero_tasks_and_partitions(self):
        self.archive_folder("n", {"tasks.md": "# nothing"})
        stages = self.stages("n")
        self.assertEqual(stages["Merges"], "no record")
        self.assertEqual(set(self.states("n").values()), {"no record"})

    def test_merges_must_belong_to_this_build(self):
        self.init_git()
        self.git("branch", "initiative/n")
        self.git("branch", "initiative/other")
        self.merge("feat/a", "initiative/n", "Merge feat/a into initiative/n", "2026-01-05T00:00:00+00:00")
        self.git("branch", "-D", "feat/a")
        self.merge("feat/a", "initiative/other", "Merge feat/a into initiative/other", "2026-01-15T00:00:00+00:00")
        self.archive_folder("n", {"tasks.md": tasks_md(feat_a=["- [ ] x"])})
        self.assertEqual(self.stages("n")["feat/a"], "no record")
        self.git("branch", "-D", "feat/a")
        self.merge("feat/a", "initiative/n", "Merge feat/a (note) into initiative/n", "2026-01-15T00:00:00+00:00")
        stages = self.stages("n")
        self.assertEqual((stages["feat/a"], stages["Merges"]), ("done", "done"))

    def finished_small(self, name: str, spec: str, branch: str) -> None:
        self.git("checkout", "-q", "main")
        self.git("checkout", "-q", "-b", branch)
        lines = "\n".join(ALL_GATE_LINES)
        self.archive_folder(name, {spec: f"## Tasks\n{lines}\n", "review.md": f"## Code Review: {branch}\n**Verdict: PASS**\n"}, branches=(branch,))
        (self.cicadas_dir / "canon" / f"{name}.md").write_text("x")
        self.commit("archive", "2026-01-20T00:00:00+00:00", ".cicadas")
        self.merge(branch, "main", f"Merge pull request #9 from o/{branch}", "2026-01-21T00:00:00+00:00")

    def test_finished_tweak_shows_done(self):
        self.init_git()
        for name, spec, branch in (("t", "tweaklet.md", "tweak/t"), ("b", "buglet.md", "fix/b")):
            self.finished_small(name, spec, branch)
            self.assertEqual(set(self.states(name).values()), {"done"}, self.states(name))
            stages = self.stages(name)
            self.assertEqual(set(stages.values()), {"done"}, stages)
            self.assertNotIn("Merges", stages)
            self.assertIn(branch, stages)


class TestPage(ReportCase):
    def test_cli_default_output_and_errors(self):
        folder = self.write("active/n", {"tasks.md": "- [ ] x"})
        result = self.cli("n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "Generated: .cicadas/active/n/report.html")
        self.assertTrue((folder / "report.html").is_file())
        missing = self.cli("no-such-name", "--output", "x.html")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("[ERR]  No draft, active or archived initiative named 'no-such-name'.", missing.stdout + missing.stderr)
        self.assertFalse((self.root / "x.html").exists())
        bad = self.cli("n", "--output", "no/such/dir/x.html")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("[ERR]  Could not write", bad.stdout + bad.stderr)

    def test_links_survive_archive_and_symlinked_output(self):
        self.init_git()
        self.write("active/n", {"tasks.md": "- [ ] x", "requirements.md": "r", "ux.md": "u"})
        self.register("n")
        self.assertEqual(self.cli("n").returncode, 0)
        inside = self.cicadas_dir / "active" / "n" / "report.html"
        self.assertEqual(len(assert_links_resolve(self, inside)), 3)
        archived = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "archive.py"), "n", "--type", "initiative"], cwd=self.root, capture_output=True, text=True
        )
        self.assertEqual(archived.returncode, 0, archived.stderr)
        moved = next((self.cicadas_dir / "archive").iterdir()) / "report.html"
        self.assertEqual(len(assert_links_resolve(self, moved)), 3)
        (self.root / "deep" / "er").mkdir(parents=True)
        (self.root / "link").symlink_to(self.root / "deep" / "er")
        self.assertEqual(self.cli("n", "--output", "link/out.html").returncode, 0)
        self.assertEqual(len(assert_links_resolve(self, self.root / "link" / "out.html")), 3)

    def test_self_contained_escaped_and_worded(self):
        nasty = '<script>alert("x")</script>'
        event = {"timestamp": KICKOFF, "type": "partition.complete", "branch": "feat/<b>", "data": {"summary": nasty}}
        self.write(
            "active/n",
            {
                "tasks.md": f"- [ ] {nasty}\n- [ ] Run lint {nasty}\n- [x] Security review\n- [ ] Run QA testing",
                "events.jsonl": json.dumps(event),
                "review.md": f"## Code Review: {nasty}\n**Verdict: PASS**",
            },
        )
        self.register("n")
        page = self.page("n")
        parsed = parse_page(page)
        self.assertNotIn("script", parsed.tags)
        self.assertNotIn("<script", page)
        self.assertIn("&lt;script&gt;", page)
        for tag in ("link", "img", "iframe"):
            self.assertNotIn(tag, parsed.tags)
        self.assertNotIn("@import", page)
        self.assertNotIn("url(", page)
        self.assertIn("Content-Security-Policy", page)
        self.assertIn("prefers-color-scheme: dark", page)
        for word in ("Not run", "Not recorded", "Passed"):
            self.assertRegex(page, rf'aria-hidden="true">[^<]*</span> {word}')
        self.assertRegex(page, r"Generated \d{4}-\d\d-\d\d \d\d:\d\d UTC")
        self.assertEqual(parsed.tags.count("h1"), 1)

    def test_needs_attention_lists_ten_then_expands(self):
        self.write("active/n", {"tasks.md": "\n".join(f"- [ ] thing {i}" for i in range(13))})
        page = self.page("n")
        self.assertIn("What you need to do", page)
        self.assertEqual(page.count("Unfinished task:"), 13)
        self.assertRegex(page, r"<summary>\d+ more</summary>")

    def test_extra_gate_row_appears(self):
        self.write("active/n", {"tasks.md": "- [x] Run load testing"})
        build = self.build("n")
        rule = ev.Rule("task", (r"load testing",), verbs=("run",))
        gates = ev.evaluate_gates(build, (*ev.GATES, ev.Gate("load", "Load testing", (rule,))))
        self.assertEqual(gates[-1].state, "done")
        view = make_view(build, gates, [], self.root)
        self.assertIn("Load testing", render(build, gates, build.folder / "r.html", view))


class TestRealArchives(ReportCase):
    def test_every_archive_renders_with_working_links(self):
        archive = REPO / ".cicadas" / "archive"
        os.chdir(REPO)
        for folder in sorted(p for p in archive.iterdir() if p.is_dir()):
            build = ev.load(folder.name, REPO)
            self.assertIsNotNone(build, folder.name)
            output = self.root / f"{folder.name}.html"
            output.write_text(render_page(build, output, REPO), encoding="utf-8")
            assert_links_resolve(self, output)


if __name__ == "__main__":
    unittest.main()
