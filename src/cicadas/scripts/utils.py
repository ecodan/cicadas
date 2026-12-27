# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from worktrees import list_worktrees, write_owner


def package_version() -> str:
    """Installed package version from metadata, falling back to the checkout's pyproject.toml, else 'unknown'."""
    try:
        return importlib.metadata.version("cicadas")
    except importlib.metadata.PackageNotFoundError:
        pass
    import tomllib

    for parent in Path(__file__).resolve().parents:
        candidate = parent / "pyproject.toml"
        if candidate.exists():
            try:
                return str(tomllib.loads(candidate.read_text())["project"]["version"])
            except (OSError, KeyError, tomllib.TOMLDecodeError):
                return "unknown"
    return "unknown"


def get_project_root():
    """Detect .cicadas folder or .git folder to find root."""
    curr = Path.cwd()
    home: Path = Path(os.path.expanduser("~")).resolve()  # the current folder is given resolved
    for parent in [curr] + list(curr.parents):
        state: Path = parent / ".cicadas"
        # `~/.cicadas` holds the user's settings; alone it must not turn the home folder into a project
        is_state: bool = state.exists() and (parent.resolve() != home or (state / "registry.json").exists())
        if is_state or (parent / ".git").exists():
            return parent
    return curr


def get_registry_dir() -> Path:
    return get_project_root() / ".cicadas"


def get_default_branch(root: Path | None = None) -> str:
    """Detect the default branch (main, master, etc.) from git."""
    root = root or get_project_root()
    try:
        # Check symbolic-ref for the remote HEAD
        res = subprocess.check_output(["git", "symbolic-ref", "refs/remotes/origin/HEAD"], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
        return res.split("/")[-1]
    except Exception:
        # Fallback 1: check if 'main' exists locally
        try:
            subprocess.check_call(["git", "show-ref", "--verify", "--quiet", "refs/heads/main"], cwd=root)
            return "main"
        except Exception:
            # Fallback 2: preserve existing legacy repositories.
            try:
                subprocess.check_call(["git", "show-ref", "--verify", "--quiet", "refs/heads/master"], cwd=root)
                return "master"
            except Exception:
                # Fallback 3: greenfield repositories default to 'main'.
                return "main"


def default_ref(root: Path) -> str | None:
    """The ref that holds the merged state of the default branch, or None when there is none.

    The local default branch, unless origin has commits it lacks (pull requests merge on the remote and
    `git fetch` does not move the local branch). `get_default_branch` stays the branch's name.
    """

    def ok(*args: str) -> bool:
        return subprocess.run(["git", *args], cwd=root, capture_output=True).returncode == 0

    name = get_default_branch(root)
    has_local = ok("rev-parse", "--verify", "--quiet", f"refs/heads/{name}^{{commit}}")
    if ok("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}^{{commit}}"):
        if has_local and ok("merge-base", "--is-ancestor", f"refs/remotes/origin/{name}", f"refs/heads/{name}"):
            return name
        return f"origin/{name}"
    return name if has_local else None


def shorten_home(value: Any) -> Any:
    """Replace the home directory with `~` in every string, so committed files carry no username."""
    if isinstance(value, dict):
        return {key: shorten_home(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [shorten_home(item) for item in value]
    if not isinstance(value, (str, Path)):
        return value
    home: str = os.path.expanduser("~").rstrip(os.sep)
    if not home:
        return str(value)
    return re.sub(re.escape(home) + r"(?![\w-]|\.\w)", "~", str(value))


def _expand_worktree_paths(value: Any) -> Any:
    """Undo `shorten_home` for `worktree_path`, the one saved path that scripts open."""
    if isinstance(value, dict):
        out: dict = {key: _expand_worktree_paths(item) for key, item in value.items()}
        saved: Any = out.get("worktree_path")
        if isinstance(saved, str) and saved.startswith("~/"):
            out["worktree_path"] = os.path.expanduser(saved)
        return out
    if isinstance(value, list):
        return [_expand_worktree_paths(item) for item in value]
    return value


def load_json(path):
    if not path.exists():
        return {}
    with open(path) as f:
        return _expand_worktree_paths(json.load(f))


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Convert Path objects to strings for JSON serialization
    def path_serializer(obj):
        if isinstance(obj, Path):
            return str(obj)
        raise TypeError(f"Type {type(obj)} not serializable")

    with open(path, "w") as f:
        json.dump(shorten_home(data), f, indent=2, default=path_serializer)


# Findings point a reader at flaws, so they stay on this machine. These are the names a build folder, or
# `.cicadas/` itself, holds them under. The rules are anchored there: an un-ignore rule would override the
# project's own ignore rules below it.
LOCAL_ONLY: tuple[str, ...] = ("reviews", "review.md", "security-review.md", "report.html", "review-input", "spec-review.json", "escalation.md")
IGNORE_RULES: tuple[str, ...] = (
    *(f"{folder}{name}" for folder in ("/", "drafts/*/", "active/*/", "archive/*/") for name in LOCAL_ONLY),
    "archive/*/feedback/",
    "archive/**/review-feedback.md",
)
ATTRIBUTE_RULES: tuple[str, ...] = ("checks.jsonl merge=union",)  # parallel branches append to it
RULE_FILES: tuple[str, ...] = (".cicadas/.gitignore", ".cicadas/.gitattributes")


def ensure_ignore_rules(root: Path) -> None:
    """Add any missing ignore and attribute rules under `.cicadas/`, keeping the lines already there. Never fails."""
    if not (root / ".cicadas").is_dir():
        return
    for name, rules in zip(RULE_FILES, (IGNORE_RULES, ATTRIBUTE_RULES), strict=True):
        path: Path = root / name
        if path.is_symlink():  # it would be written wherever the link points
            print(f"[WARN] {name} is a link and was left alone. Keep review findings out of git by hand.", file=sys.stderr)
            continue
        try:
            old: bytes = path.read_bytes() if path.exists() else b""
            present: set[bytes] = {line.strip() for line in old.splitlines()}
            missing: list[str] = [rule for rule in rules if rule.encode() not in present]
            if missing:
                joint: bytes = b"" if not old or old.endswith(b"\n") else b"\n"
                with open(path, "ab") as handle:
                    handle.write(joint + "".join(f"{rule}\n" for rule in missing).encode())
        except OSError as error:
            print(f"[WARN] Could not update {name}: {error.strerror}. Keep review findings out of git by hand.", file=sys.stderr)


def load_config() -> dict:
    """Load shared Cicadas config from the primary worktree."""
    return load_json(get_registry_dir() / "config.json")


REVIEW_SETTINGS: tuple[str, ...] = ("review_model", "review_tool")
# A model or tool name: it goes on a command line, so it must not look like an option.
SETTING_VALUE: re.Pattern[str] = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]{0,199}")


def user_config_path() -> Path:
    override: str | None = os.environ.get("CICADAS_GLOBAL_CONFIG")
    return Path(override).expanduser() if override else Path(os.path.expanduser("~")) / ".cicadas" / "config.json"


def _read_settings(path: Path) -> dict:
    """The JSON object in a settings file; {} when it is missing. Raises ValueError when it cannot be read."""
    if not path.exists():
        return {}
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"could not read {path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path} does not hold a JSON object")
    return data


def review_setting(key: str) -> tuple[str | None, str | None]:
    """(value, "project" or "user") for `review_model` or `review_tool`; (None, None) when neither file sets it."""
    for source, path in (("project", get_registry_dir() / "config.json"), ("user", user_config_path())):
        try:
            value: Any = _read_settings(path).get(key)
        except ValueError as error:
            print(f"[WARN] Ignoring the {source} settings: {error}", file=sys.stderr)
            continue
        if isinstance(value, str) and SETTING_VALUE.fullmatch(value):
            return value, source
        if value is not None:
            print(f"[WARN] Ignoring {key} in the {source} settings: not a usable value.", file=sys.stderr)
    return None, None


def save_user_settings(values: dict[str, str]) -> Path:
    """Set only these keys in the user file. Raises ValueError, leaving the file alone, when it cannot be read."""
    for key, value in values.items():
        if key not in REVIEW_SETTINGS or not SETTING_VALUE.fullmatch(value):
            raise ValueError(f"'{value}' is not a usable {key}")
    path: Path = user_config_path()
    data: dict = _read_settings(path)
    data.update(values)
    path.parent.mkdir(parents=True, exist_ok=True)
    target: Path = path.resolve()  # keep a linked settings file linked
    temporary: Path = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, target)
    return path


def active_dir_name_for_branch(branch_name: str, initiative: str | None = None) -> str:
    """Return the active spec directory name for a branch or initiative key."""
    if initiative:
        return initiative
    if "/" in branch_name:
        return branch_name.split("/", 1)[1]
    return branch_name


REPO_METADATA_FILENAME = "repo.json"
REPO_TREE_FILENAME = "repo-tree.jsonl"
REPO_CONTEXT_FILENAME = "repo-context.md"
EXCLUDED_COMPLEXITY_PREFIXES = (
    ".agents",
    ".claude",
    ".cursor",
    ".direnv",
    ".idea",
    ".next",
    ".nuxt",
    ".tox",
    ".venv",
    ".vscode",
    ".rovodev",
    ".build",
    ".cache",
    ".coverage",
    ".cicadas/active",
    ".cicadas/archive",
    ".cicadas/drafts",
    ".cicadas/canon",
    ".cicadas-skill",
    "build",
    "coverage",
    "dist",
    "docs",
    "node_modules",
    "out",
    "target",
    "venv",
)

SOURCE_CLASS_CODE = "code"
SOURCE_CLASS_TEST = "test"
SOURCE_CLASS_DOCUMENTATION = "documentation"
SOURCE_CLASS_CONFIG = "config"
SOURCE_CLASS_GENERATED_OR_LOCAL = "generated_or_local"
SOURCE_CLASS_UNKNOWN = "unknown"

CODE_EXTENSIONS = {
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".go",
    ".h",
    ".hpp",
    ".java",
    ".js",
    ".jsx",
    ".kt",
    ".kts",
    ".php",
    ".py",
    ".rb",
    ".rs",
    ".scala",
    ".sh",
    ".sql",
    ".swift",
    ".ts",
    ".tsx",
}
DOCUMENTATION_EXTENSIONS = {
    ".adoc",
    ".md",
    ".mdx",
    ".rst",
    ".txt",
}
CONFIG_EXTENSIONS = {
    ".bazel",
    ".cfg",
    ".conf",
    ".gradle",
    ".ini",
    ".json",
    ".lock",
    ".properties",
    ".toml",
    ".xml",
    ".yaml",
    ".yml",
}
CONFIG_FILENAMES = {
    ".gitignore",
    "BUILD",
    "BUILD.bazel",
    "Cargo.toml",
    "Dockerfile",
    "Makefile",
    "MODULE.bazel",
    "WORKSPACE",
    "WORKSPACE.bazel",
    "build.gradle",
    "build.gradle.kts",
    "package.json",
    "pnpm-workspace.yaml",
    "pom.xml",
    "pyproject.toml",
    "settings.gradle",
    "settings.gradle.kts",
}
TEST_PATH_SEGMENTS = {
    "__tests__",
    "spec",
    "specs",
    "test",
    "tests",
}


def canon_dir(root: Path | None = None) -> Path:
    if root is None:
        root = get_project_root()
    return root / ".cicadas" / "canon"


def repo_metadata_path(root: Path | None = None) -> Path:
    return canon_dir(root) / REPO_METADATA_FILENAME


def repo_tree_path(root: Path | None = None) -> Path:
    return canon_dir(root) / REPO_TREE_FILENAME


def repo_context_path(root: Path | None = None) -> Path:
    return canon_dir(root) / REPO_CONTEXT_FILENAME


def load_repo_metadata(canon_root: Path | None = None) -> dict | None:
    path = repo_metadata_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_METADATA_FILENAME
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid {REPO_METADATA_FILENAME}: {exc}") from exc


def save_repo_metadata(data: dict, canon_root: Path | None = None) -> Path:
    path = repo_metadata_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_METADATA_FILENAME
    save_json(path, data)
    return path


def load_repo_tree(canon_root: Path | None = None) -> list[dict] | None:
    path = repo_tree_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_TREE_FILENAME
    if not path.exists():
        return None

    entries: list[dict] = []
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid {REPO_TREE_FILENAME} line {lineno}: {exc}") from exc
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid {REPO_TREE_FILENAME} line {lineno}: expected object")
        entries.append(entry)
    return entries


def save_repo_tree(entries: list[dict], canon_root: Path | None = None) -> Path:
    path = repo_tree_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_TREE_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for entry in entries:
            f.write(json.dumps(entry, sort_keys=True))
            f.write("\n")
    return path


def load_repo_context(canon_root: Path | None = None) -> str | None:
    path = repo_context_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_CONTEXT_FILENAME
    if not path.exists():
        return None
    return path.read_text()


def save_repo_context(text: str, canon_root: Path | None = None) -> Path:
    path = repo_context_path(canon_root if canon_root is not None else None)
    if canon_root is not None and canon_root.name == "canon":
        path = canon_root / REPO_CONTEXT_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _match_path_prefix(rel_path: str, prefixes: list[str]) -> bool:
    normalized = rel_path.strip("/")
    for prefix in prefixes:
        candidate = prefix.strip("/")
        if normalized == candidate or normalized.startswith(f"{candidate}/"):
            return True
    return False


def _extract_frontmatter(text: str) -> str:
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---\n", 4)
    if end == -1:
        return ""
    return text[4:end]


def _parse_frontmatter_list(frontmatter: str, key: str) -> list[str]:
    if not frontmatter:
        return []
    lines = frontmatter.splitlines()
    values: list[str] = []
    collecting = False
    indent = None
    for line in lines:
        if not collecting:
            if re.match(rf"^{re.escape(key)}:\s*$", line):
                collecting = True
                continue
            inline = re.match(rf"^{re.escape(key)}:\s*\[(.*?)\]\s*$", line)
            if inline:
                raw = inline.group(1).strip()
                if not raw:
                    return []
                return [item.strip().strip("\"'") for item in raw.split(",") if item.strip()]
            continue
        if not line.strip():
            continue
        current_indent = len(line) - len(line.lstrip(" "))
        if indent is None:
            indent = current_indent
        if current_indent < indent or not line.lstrip().startswith("- "):
            break
        values.append(line.lstrip()[2:].strip().strip("\"'"))
    return values


def extract_modules_from_doc(text: str) -> list[str]:
    return _parse_frontmatter_list(_extract_frontmatter(text), "modules")


def changed_paths_since_last_commit(root: Path) -> list[str]:
    try:
        output = subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD~1", "HEAD"],
            cwd=root,
            stderr=subprocess.DEVNULL,
        ).decode()
    except Exception:
        return []
    return [line.strip() for line in output.splitlines() if line.strip()]


def _normalize_scope_paths(paths: list[str]) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for path in paths:
        candidate = path.strip().strip("/")
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        normalized.append(candidate)
    return normalized


def _slice_paths(slice_info: dict) -> list[str]:
    return _normalize_scope_paths(slice_info.get("paths", []))


def _doc_matches_scope(doc_path: str, scope: set[str]) -> bool:
    if not scope:
        return True
    normalized = doc_path.strip("/")
    if normalized in scope:
        return True
    for prefix in scope:
        if normalized == prefix or normalized.startswith(f"{prefix}/"):
            return True
    return False


def _slice_doc_scope(slice_names: list[str], minimum_slice_files: list[str]) -> set[str]:
    scope: set[str] = set()
    for name in slice_names:
        for file_name in minimum_slice_files:
            scope.add(f"slices/{name}/{file_name}")
        scope.add(f"slices/{name}")
    return scope


def should_refresh_global_orientation(active_docs: dict[str, str], changed_paths: list[str], touched_slice_names: list[str]) -> bool:
    broad_keywords = (
        "repo-wide",
        "global",
        "system-wide",
        "cross-cutting",
        "architecture",
        "convention",
        "workflow",
        "bootstrap",
        "migration",
    )
    combined = "\n".join(active_docs.values()).lower()
    if any(keyword in combined for keyword in broad_keywords):
        return True
    if any(path in {"README.md", "pyproject.toml"} for path in changed_paths):
        return True
    return len(touched_slice_names) > 1


def should_expand_to_neighboring_slices(active_docs: dict[str, str], changed_paths: list[str]) -> bool:
    boundary_keywords = ("boundary", "interface", "invariant", "neighbor", "adjacent", "cross-slice", "compatibility")
    combined = "\n".join(active_docs.values()).lower()
    return any(keyword in combined for keyword in boundary_keywords)


def build_reconcile_scope(
    repo_metadata: dict | None,
    active_docs: dict[str, str],
    changed_paths: list[str],
) -> dict:
    repo_mode = (repo_metadata or {}).get("repo_mode", "normal-repo")
    if repo_mode not in {"large-repo", "mega-repo"}:
        return {
            "mode": "full",
            "repo_mode": repo_mode,
            "reason": "normal-repo uses full initiative-end synthesis",
            "touched_paths": changed_paths,
            "touched_slices": [],
            "neighbor_slices": [],
            "global_docs": ["product-overview.md", "tech-overview.md", "summary.md"],
            "canon_doc_scope": [],
            "code_scope": [],
        }

    canon_plan = (repo_metadata or {}).get("canon_plan", {})
    minimum_slice_files = canon_plan.get("minimum_slice_files") or [
        "summary.md",
        "boundaries.md",
        "architecture.md",
        "invariants.md",
        "change-guide.md",
    ]
    candidate_slices = (repo_metadata or {}).get("candidate_slices") or []
    module_hints = _normalize_scope_paths(
        [
            module
            for text in active_docs.values()
            for module in extract_modules_from_doc(text)
        ]
    )
    scope_paths = _normalize_scope_paths(changed_paths + module_hints)
    touched_slice_names: list[str] = []
    touched_code_scope: list[str] = []
    for slice_info in candidate_slices:
        slice_name = slice_info.get("name")
        slice_paths = _slice_paths(slice_info)
        if not slice_name or not slice_paths:
            continue
        if any(_doc_matches_scope(path, set(slice_paths)) for path in scope_paths):
            touched_slice_names.append(slice_name)
            touched_code_scope.extend(slice_paths)

    if not touched_slice_names and candidate_slices:
        first = candidate_slices[0]
        touched_slice_names = [first.get("name")]
        touched_code_scope = _slice_paths(first)

    neighbor_slices: list[str] = []
    if should_expand_to_neighboring_slices(active_docs, changed_paths):
        for slice_info in candidate_slices:
            name = slice_info.get("name")
            if name and name not in touched_slice_names:
                neighbor_slices.append(name)
                break

    global_docs = ["summary.md"]
    if should_refresh_global_orientation(active_docs, changed_paths, touched_slice_names):
        global_docs = ["product-overview.md", "tech-overview.md", "summary.md"]

    canon_scope = set(global_docs)
    canon_scope.update(_slice_doc_scope(touched_slice_names + neighbor_slices, minimum_slice_files))
    return {
        "mode": "targeted",
        "repo_mode": repo_mode,
        "reason": "large/mega repo initiative completion uses targeted canon reconcile",
        "touched_paths": scope_paths,
        "touched_slices": touched_slice_names,
        "neighbor_slices": neighbor_slices,
        "global_docs": global_docs,
        "canon_doc_scope": sorted(canon_scope),
        "code_scope": _normalize_scope_paths(touched_code_scope),
    }


def scale_exclusion_reason(rel_path: str) -> str | None:
    normalized = rel_path.strip("/")
    if not normalized or normalized in {".git", "__pycache__"}:
        return "internal"
    if normalized.startswith(".cicadas/") and not normalized.startswith(".cicadas/canon/summary.md"):
        return "cicadas-internal"
    if normalized.startswith(".cicadas-skill/"):
        return "cicadas-internal"
    for prefix in EXCLUDED_COMPLEXITY_PREFIXES:
        if normalized == prefix or normalized.startswith(f"{prefix}/"):
            return "generated-or-local"
    return None


def _is_test_like_path(rel_path: str) -> bool:
    normalized = rel_path.strip("/")
    if not normalized:
        return False
    parts = normalized.split("/")
    lower_parts = [part.lower() for part in parts]
    if any(part in TEST_PATH_SEGMENTS for part in lower_parts[:-1]):
        return True
    filename = lower_parts[-1]
    path = Path(normalized)
    stem = path.stem
    ext = path.suffix.lower()
    return (
        filename.startswith("test_")
        or filename.endswith("_test.py")
        or filename.endswith("_tests.py")
        or filename.endswith(".test.js")
        or filename.endswith(".test.jsx")
        or filename.endswith(".test.ts")
        or filename.endswith(".test.tsx")
        or filename.endswith(".spec.js")
        or filename.endswith(".spec.jsx")
        or filename.endswith(".spec.ts")
        or filename.endswith(".spec.tsx")
        or (ext in {".java", ".kt", ".kts", ".cs", ".scala"} and (stem.endswith("Test") or stem.endswith("Tests")))
    )


def classify_source_path(rel_path: str, extension: str | None = None) -> str:
    """Classify repository paths for source-aware scan routing."""
    normalized = rel_path.strip("/")
    if not normalized:
        return SOURCE_CLASS_UNKNOWN
    if scale_exclusion_reason(normalized) is not None:
        return SOURCE_CLASS_GENERATED_OR_LOCAL

    path = Path(normalized)
    ext = (extension if extension is not None else path.suffix).lower()
    filename = path.name
    if ext in CODE_EXTENSIONS:
        return SOURCE_CLASS_TEST if _is_test_like_path(normalized) else SOURCE_CLASS_CODE
    if ext in DOCUMENTATION_EXTENSIONS:
        return SOURCE_CLASS_DOCUMENTATION
    if ext in CONFIG_EXTENSIONS or filename in CONFIG_FILENAMES:
        return SOURCE_CLASS_CONFIG
    return SOURCE_CLASS_UNKNOWN


def path_counts_toward_complexity(rel_path: str) -> bool:
    return scale_exclusion_reason(rel_path) is None


def entry_counts_toward_complexity(entry: dict) -> bool:
    explicit = entry.get("counts_toward_scale")
    if explicit is not None:
        return bool(explicit)
    return path_counts_toward_complexity(entry.get("path", ""))


def infer_repo_mode_from_signals(
    top_level_dirs: list[str],
    build_paths: list[str],
    test_paths: list[str],
    runtime_paths: list[str],
) -> tuple[str, list[dict], dict]:
    ownership_candidates = runtime_paths[:]

    subsystem_breadth = min(5, max(1, len(top_level_dirs) // 4 + (1 if len(top_level_dirs) >= 3 else 0)))
    layer_diversity = min(5, max(1, sum(bool(paths) for paths in [build_paths, test_paths, runtime_paths]) + (1 if len(runtime_paths) > 2 else 0)))
    ownership_zone_count = min(5, max(1, len(ownership_candidates) // 3 + (1 if len(ownership_candidates) >= 2 else 0)))
    path_diversity = min(5, max(1, int(bool(build_paths)) + int(bool(test_paths)) + (1 if len(runtime_paths) > 1 else 0)))
    routing_difficulty = min(
        5,
        max(
            1,
            ownership_zone_count
            + (1 if len(runtime_paths) > 2 else 0)
            + (1 if path_diversity >= 4 else 0),
        ),
    )

    heuristic_scores = {
        "subsystem_breadth": subsystem_breadth,
        "layer_diversity": layer_diversity,
        "ownership_zone_count": ownership_zone_count,
        "path_diversity": path_diversity,
        "routing_difficulty": routing_difficulty,
    }

    max_score = max(heuristic_scores.values())
    if ownership_zone_count <= 1 and subsystem_breadth <= 2 and len(runtime_paths) <= 2:
        mode = "normal-repo"
    elif routing_difficulty >= 4 and ownership_zone_count >= 3:
        mode = "mega-repo"
    elif max_score >= 3:
        mode = "large-repo"
    else:
        mode = "normal-repo"

    evidence = [
        {
            "signal": "top_level_subsystems",
            "observation": f"Found {len(top_level_dirs)} top-level directories worth scanning.",
            "weight": "medium",
        },
        {
            "signal": "ownership_zone_candidates",
            "observation": f"Found {len(ownership_candidates)} likely ownership zones from directory boundaries.",
            "weight": "high" if ownership_zone_count >= 4 else "medium",
        },
        {
            "signal": "path_diversity",
            "observation": f"Detected build/test/runtime path diversity across {len(build_paths)} build, {len(test_paths)} test, and {len(runtime_paths)} runtime paths.",
            "weight": "high" if path_diversity >= 4 else "medium",
        },
    ]
    return mode, evidence, heuristic_scores


def _meaningful_test_roots(entries: list[dict]) -> list[str]:
    roots = {
        entry.get("path", "").split("/", 1)[0]
        for entry in entries
        if entry.get("path", "").startswith("tests")
    }
    return sorted(root for root in roots if root)


def _meaningful_runtime_areas(dir_entries: list[dict]) -> list[str]:
    runtime_prefixes = ("src", "app", "packages", "services")
    areas: set[str] = set()
    for entry in dir_entries:
        path = entry.get("path", "")
        if not entry_counts_toward_complexity(entry):
            continue
        parts = path.split("/")
        if not parts or parts[0] not in runtime_prefixes:
            continue
        if parts[0] == "src" and len(parts) >= 2:
            areas.add("/".join(parts[:2]))
        else:
            areas.add(parts[0])
    return sorted(areas)


def build_canon_plan(repo_metadata: dict | None) -> dict:
    if not repo_metadata:
        return {
            "repo_mode": "legacy",
            "strategy": "flat",
            "top_level": ["product-overview.md", "ux-overview.md", "tech-overview.md", "summary.md"],
            "directories": ["modules"],
            "prefer_context": False,
            "module_snapshot_policy": "full",
        }

    canon_plan = repo_metadata.get("canon_plan", {})
    top_level = list(
        dict.fromkeys(
            (canon_plan.get("orientation") or [])
            + (canon_plan.get("root_docs") or [])
        )
    )
    directories: list[str] = []
    if canon_plan.get("slice_dirs"):
        directories.extend([directory.rstrip("/") for directory in canon_plan.get("slice_dirs", [])])
    if canon_plan.get("module_dirs"):
        directories.extend([directory.rstrip("/") for directory in canon_plan.get("module_dirs", [])])
    module_policy = canon_plan.get("module_snapshots", "full")
    if module_policy != "minimal" and "modules" not in directories:
        directories.append("modules")
    return {
        "repo_mode": repo_metadata.get("repo_mode", "normal-repo"),
        "strategy": canon_plan.get("strategy", "flat"),
        "top_level": top_level or ["product-overview.md", "tech-overview.md", "summary.md"],
        "directories": list(dict.fromkeys(directories)),
        "prefer_context": True,
        "module_snapshot_policy": module_policy,
    }


def enumerate_canon_targets(plan: dict) -> list[str]:
    targets = list(plan.get("top_level", []))
    for directory in plan.get("directories", []):
        targets.append(f"{directory}/")
    return targets


def infer_repo_mode(repo_tree: list[dict] | None, repo_metadata: dict | None = None) -> tuple[str, list[dict], dict]:
    if repo_metadata and repo_metadata.get("repo_mode") and repo_metadata.get("classification", {}).get("heuristic_scores"):
        return (
            repo_metadata["repo_mode"],
            list(repo_metadata.get("classification", {}).get("evidence", [])),
            dict(repo_metadata.get("classification", {}).get("heuristic_scores", {})),
        )

    entries = repo_tree or []
    dir_entries = [entry for entry in entries if entry.get("kind") == "directory"]
    file_entries = [entry for entry in entries if entry.get("kind") == "file"]
    top_level_dirs = [
        entry
        for entry in dir_entries
        if "/" not in entry.get("path", "").strip("/")
        and entry_counts_toward_complexity(entry)
    ]
    build_paths = [entry["path"] for entry in file_entries if entry.get("path") in {"pyproject.toml", "package.json", "Makefile", "Dockerfile", "install.sh"}]
    test_paths = _meaningful_test_roots(entries)
    runtime_paths = _meaningful_runtime_areas(dir_entries)
    return infer_repo_mode_from_signals(
        top_level_dirs=[entry.get("path", "") for entry in top_level_dirs],
        build_paths=build_paths,
        test_paths=test_paths,
        runtime_paths=runtime_paths,
    )


def generate_repo_context(repo_metadata: dict, repo_tree: list[dict] | None = None) -> str:
    repo_mode = repo_metadata.get("repo_mode", "unknown")
    scan = repo_metadata.get("scan", {})
    dominant_languages = scan.get("dominant_languages", [])
    source_file_count = int(scan.get("source_file_count", 0) or 0)
    code_file_count = int(scan.get("code_file_count", 0) or 0)
    test_file_count = int(scan.get("test_file_count", 0) or 0)
    documentation_file_count = int(scan.get("documentation_file_count", 0) or 0)
    generated_or_local_file_count = int(scan.get("generated_or_local_file_count", 0) or 0)
    config_file_count = int(scan.get("config_file_count", 0) or 0)
    unknown_file_count = int(scan.get("unknown_file_count", 0) or 0)
    estimated_code_loc = int(scan.get("estimated_code_loc", 0) or 0)
    estimated_documentation_loc = int(scan.get("estimated_documentation_loc", 0) or 0)
    build_systems = scan.get("build_systems", [])
    build_paths = scan.get("build_paths", [])
    test_paths = scan.get("test_paths", [])
    runtime_paths = scan.get("runtime_package_surfaces") or scan.get("runtime_paths", [])
    major_code_zones = scan.get("major_code_zones") or scan.get("ownership_zone_candidates", [])
    declared_modules = scan.get("declared_modules", [])
    lines = [
        "# Repo Context",
        "",
        f"- Repo mode candidate: `{repo_mode}`",
        f"- Dominant languages: {', '.join(f'`{lang}`' for lang in dominant_languages) if dominant_languages else '`unknown`'}",
        f"- Source volume: `{source_file_count}` source/test files (`{code_file_count}` code, `{test_file_count}` test) and `{estimated_code_loc}` estimated code LoC",
        f"- Documentation/context volume: `{documentation_file_count}` documentation files and `{estimated_documentation_loc}` estimated documentation LoC",
        f"- Non-source inventory: `{config_file_count}` config files, `{unknown_file_count}` unknown files, `{generated_or_local_file_count}` generated/local files",
        f"- Build systems: {', '.join(f'`{item}`' for item in build_systems) if build_systems else '`unknown`'}",
        f"- Declared modules: {', '.join(f'`{item}`' for item in declared_modules[:6]) if declared_modules else '`none detected`'}",
        "- Major code zones:",
    ]
    if major_code_zones:
        for path in major_code_zones[:5]:
            lines.append(f"  - `{path}`")
    else:
        lines.append("  - `unknown`")
    lines.extend(
        [
            "- Build/test/runtime surfaces:",
            f"  - Build: {', '.join(f'`{path}`' for path in build_paths) if build_paths else '`unknown`'}",
            f"  - Test: {', '.join(f'`{path}`' for path in test_paths) if test_paths else '`unknown`'}",
            f"  - Runtime: {', '.join(f'`{path}`' for path in runtime_paths) if runtime_paths else '`unknown`'}",
        ]
    )
    candidate_slices = repo_metadata.get("candidate_slices") or []
    if repo_mode in {"large-repo", "mega-repo"} and candidate_slices:
        lines.append("- Seeded slices:")
        for slice_info in candidate_slices[:3]:
            paths = ", ".join(f"`{path}`" for path in slice_info.get("paths", [])[:3]) or "`unknown`"
            lines.append(f"  - `{slice_info.get('name', 'unknown')}` -> {paths}")
    if major_code_zones:
        lines.append(f"- Routing note: Start with `{major_code_zones[0]}` and expand to neighboring areas only if needed.")
    elif repo_tree:
        first = next(
            (
                entry.get("path")
                for entry in repo_tree
                if entry.get("kind") == "directory" and entry.get("path") and entry_counts_toward_complexity(entry)
            ),
            None,
        )
        lines.append(f"- Routing note: Start with `{first}`." if first else "- Routing note: Start with top-level runtime paths.")
    return "\n".join(lines) + "\n"


def collect_code_context(root: Path, modules: list[str], repo_tree: list[dict] | None = None) -> dict[str, str]:
    code_context: dict[str, str] = {}
    matched_any = False
    root = root.resolve()
    normalized_modules = [module.strip() for module in modules if module.strip()]
    for mod in normalized_modules:
        mod_path = root / "src" / mod.replace(".", "/")
        if not mod_path.exists():
            mod_path = root / mod.replace(".", "/")

        if mod_path.exists():
            resolved_mod_path = mod_path.resolve()
            try:
                resolved_mod_path.relative_to(root)
            except ValueError:
                continue
            matched_any = True
            for py_file in resolved_mod_path.glob("**/*.py"):
                try:
                    rel_path = py_file.resolve().relative_to(root)
                    code_context[str(rel_path)] = py_file.read_text()
                except (OSError, ValueError):
                    continue

    if matched_any or not repo_tree:
        return code_context

    high_signal_files = [
        entry.get("path")
        for entry in repo_tree
        if entry.get("kind") == "file"
        and entry.get("language") == "python"
        and _match_path_prefix(entry.get("path", ""), normalized_modules)
    ]
    for rel_str in high_signal_files[:25]:
        path = root / rel_str
        try:
            resolved_path = path.resolve()
            resolved_path.relative_to(root)
        except ValueError:
            continue
        if resolved_path.exists():
            try:
                code_context[rel_str] = resolved_path.read_text()
            except OSError:
                continue
    return code_context


def worktree_policy(config: dict | None = None) -> dict:
    """Return normalized worktree defaults with backwards-compatible fallbacks."""
    if config is None:
        config = load_config()
    policy = config.get("auto_worktrees", {})
    return {
        "initiatives": bool(policy.get("initiatives", False)),
        "lightweight": bool(policy.get("lightweight", False)),
        "parallel_features": bool(policy.get("parallel_features", True)),
    }


# ---------------------------------------------------------------------------
# Worktree utilities
# ---------------------------------------------------------------------------


class WorktreeDirtyError(Exception):
    """Raised when remove_worktree finds uncommitted changes without --force."""


def git_version_check() -> None:
    """Raise RuntimeError if git < 2.5 (worktree support requires 2.5+)."""
    try:
        out = subprocess.check_output(["git", "--version"], stderr=subprocess.DEVNULL).decode().strip()
        # e.g. "git version 2.39.2"
        parts = out.split()
        if len(parts) >= 3:
            version_str = parts[2]
            major, minor = int(version_str.split(".")[0]), int(version_str.split(".")[1])
            if (major, minor) < (2, 5):
                raise RuntimeError(f"git worktree requires git >= 2.5, found {version_str}. Please upgrade git.")
    except (IndexError, ValueError) as e:
        raise RuntimeError(f"Could not parse git version: {e}") from e


def worktree_path(repo_root: Path, branch_name: str) -> Path:
    """Compute default worktree path: sibling dir named {repo}-{branch-slug}."""
    slug = branch_name.replace("/", "-").replace("_", "-")
    return repo_root.parent / f"{repo_root.name}-{slug}"


def _parse_partitions_yaml_block(raw: str) -> list[dict]:
    """Parse YAML partitions block: try PyYAML first, fallback to minimal regex parse when yaml not installed."""
    try:
        import yaml

        parsed = yaml.safe_load(raw)
        if not isinstance(parsed, list):
            return []
        result = []
        for item in parsed:
            if not isinstance(item, dict) or "name" not in item:
                continue
            result.append(
                {
                    "name": item["name"],
                    "modules": item.get("modules", []),
                    "depends_on": item.get("depends_on", []),
                }
            )
        return result
    except Exception:
        pass
    # Fallback when PyYAML not installed: parse "- name: ...\n  modules: ...\n  depends_on: ..." blocks
    result = []
    # Split on "- name:" so first block is "- name: value\n  modules: ...", rest are "value\n  modules: ..."
    for block in re.split(r"\n-\s+name:\s*", raw):
        if not block.strip():
            continue
        # Require "modules:" so we don't accept arbitrary invalid YAML as a partition
        mod_match = re.search(r"modules:\s*\[(.*?)\]", block, re.DOTALL)
        if not mod_match:
            continue
        # First block has "name: feat/..."; subsequent blocks start with "feat/..." (name only)
        name_match = re.search(r"name:\s*([^\s\n]+)", block)
        if name_match:
            name = name_match.group(1).strip()
        else:
            first_line = re.match(r"^([^\s\n]+)", block)
            if not first_line:
                continue
            name = first_line.group(1).strip()
        modules = []
        modules = [m.strip() for m in mod_match.group(1).split(",") if m.strip()]
        depends_on = []
        dep_match = re.search(r"depends_on:\s*\[(.*?)\]", block, re.DOTALL)
        if dep_match and dep_match.group(1).strip():
            depends_on = [m.strip() for m in dep_match.group(1).split(",") if m.strip()]
        result.append({"name": name, "modules": modules, "depends_on": depends_on})
    return result


def parse_partitions_dag(approach_path: Path) -> list[dict]:
    """
    Parse the ```yaml partitions block from approach.md.
    Returns list of dicts: [{name, modules, depends_on}, ...].
    Returns [] if block absent, file missing, or parse fails — never raises.
    """
    try:
        if not approach_path.exists():
            return []
        text = approach_path.read_text()
        # Match fenced block: ```yaml partitions ... ```
        pattern = r"```yaml\s+partitions\s*\n(.*?)```"
        match = re.search(pattern, text, re.DOTALL)
        if not match:
            return []
        raw = match.group(1)
        return _parse_partitions_yaml_block(raw)
    except Exception:
        return []


def create_worktree(repo_root: Path, branch_name: str, worktree_dir: Path, initiative: str | None = None, run_ready: bool | None = None) -> Path:
    """
    Run `git worktree add {worktree_dir} {branch_name}` and record the worktree's owner.
    Idempotent: if worktree_dir is already a registered worktree, returns path and leaves its record.
    Raises subprocess.CalledProcessError (with git's message in stderr) on git failure.
    Does NOT write to registry — caller is responsible.
    """
    git_version_check()
    worktree_dir = worktree_dir.resolve()

    # Idempotency: if directory exists and is already a registered worktree, return it
    if worktree_dir.exists():
        if any(Path(wt["path"]).resolve() == worktree_dir for wt in list_worktrees(repo_root)):
            return worktree_dir
        raise subprocess.CalledProcessError(1, "git worktree add", stderr=f"Path {worktree_dir} already exists but is not a registered worktree.")

    subprocess.run(
        ["git", "worktree", "add", str(worktree_dir), branch_name],
        cwd=repo_root,
        check=True,
        capture_output=True,  # git writes to stdout, which must stay clean for `--json` callers
        text=True,
    )
    from build_record import log_worktree  # lazy: build_record imports utils

    log_worktree(repo_root, "created", worktree_dir, branch_name)
    if not write_owner(worktree_dir, branch_name, initiative, run_ready):
        print(f"[WARN] Could not record the owner of {worktree_dir}; it will show as unowned.", file=sys.stderr)
    return worktree_dir


def remove_worktree(repo_root: Path, worktree_dir: Path, force: bool = False) -> None:
    """
    Run `git worktree remove [--force] {worktree_dir}`.
    - If directory missing: prints [WARN] and returns (does not raise).
    - If uncommitted changes and not force: raises WorktreeDirtyError.
    """
    worktree_dir = worktree_dir.resolve()

    if not worktree_dir.exists():
        print(f"[WARN] Worktree directory not found (already removed): {worktree_dir}")
        # Prune stale entries from git's worktree list
        try:
            subprocess.run(["git", "worktree", "prune"], cwd=repo_root, capture_output=True)
        except Exception:
            pass
        return

    # Check for uncommitted changes before attempting removal
    if not force:
        try:
            status = subprocess.check_output(["git", "-C", str(worktree_dir), "status", "--porcelain"], stderr=subprocess.DEVNULL).decode().strip()
            if status:
                raise WorktreeDirtyError(f"Worktree has uncommitted changes: {worktree_dir}")
        except subprocess.CalledProcessError:
            pass  # If git status fails, proceed with removal attempt

    cmd = ["git", "worktree", "remove"]
    if force:
        cmd.append("--force")
    cmd.append(str(worktree_dir))

    branch: str | None = next((wt.get("branch") for wt in list_worktrees(repo_root) if Path(wt["path"]).resolve() == worktree_dir), None)
    subprocess.run(cmd, cwd=repo_root, check=True)

    from build_record import log_worktree  # lazy: build_record imports utils

    log_worktree(repo_root, "removed", worktree_dir, branch)


def emit(initiative: str, event_type: str, data: dict | None = None) -> None:
    """Emit a typed event to the initiative event log; failure is non-fatal.

    Performs a lazy import of emit_event so utils.py stays importable even in
    environments where emit_event.py's dependencies are unavailable.
    """
    try:
        from emit_event import emit_event
        emit_event(initiative, event_type, data or {})
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Hint subsystem
# ---------------------------------------------------------------------------
# ANSI escape codes — applied only when stdout is a TTY (see _colorize).

_ANSI_CYAN = "\033[36m"
_ANSI_GREEN = "\033[32m"
_ANSI_BOLD = "\033[1m"
_ANSI_DIM = "\033[2m"
_ANSI_RESET = "\033[0m"

_HINT_BOX_WIDTH = 66  # total width including border chars


def _colorize(text: str, code: str) -> str:
    """Apply an ANSI escape code to text only when stdout is a TTY."""
    if sys.stdout.isatty():
        return f"{code}{text}{_ANSI_RESET}"
    return text


def hints_enabled(args: object | None = None, config: dict | None = None) -> bool:
    """Return True when next-step hints should be printed.

    Priority (highest to lowest):
      1. ``--no-hints`` flag present on *args* → False
      2. ``config['hints'] == False`` → False
      3. stdout is not a TTY (pipe / CI) → False
      4. Otherwise → True
    """
    if args is not None and getattr(args, "no_hints", False):
        return False
    if config is not None and config.get("hints") is False:
        return False
    if not sys.stdout.isatty():
        return False
    return True


def print_hint(lines: list[str], args: object | None = None, config: dict | None = None) -> None:
    """Print a framed next-step hint block when hints are enabled.

    *lines* is a list of plain-text strings to display inside the box.
    Each line is truncated or padded to fit within the box interior
    (``_HINT_BOX_WIDTH - 4`` chars: 2 border chars + 2 padding spaces).

    The box is printed in cyan when stdout is a TTY; plain otherwise.
    Does nothing when ``hints_enabled()`` returns False.
    """
    if not hints_enabled(args, config):
        return

    # Layout: ║ (1) + space (1) + content + space (1) + ║ (1) = content + 4
    inner_width = _HINT_BOX_WIDTH - 4  # content area width
    top = _colorize("╔" + "═" * (_HINT_BOX_WIDTH - 2) + "╗", _ANSI_CYAN)
    bot = _colorize("╚" + "═" * (_HINT_BOX_WIDTH - 2) + "╝", _ANSI_CYAN)

    print(top)
    for line in lines:
        # Truncate to inner width to keep box consistent.
        truncated = line[:inner_width]
        padded = truncated.ljust(inner_width)
        border = _colorize("║", _ANSI_CYAN)
        print(f"{border} {padded} {border}")
    print(bot)


def print_tutorial_banner(step: int, total: int, title: str) -> None:
    """Print a bold tutorial step banner.

    Example::

        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
         STEP 2 of 7 — Kickoff the initiative
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    """
    divider = _colorize("━" * 53, _ANSI_BOLD)
    step_label = _colorize(f"STEP {step} of {total}", _ANSI_CYAN)
    title_text = _colorize(title, _ANSI_BOLD)
    print(divider)
    print(f" {step_label} — {title_text}")
    print(divider)


def print_tutorial_checkmark(message: str) -> None:
    """Print a green checkmark confirmation line."""
    check = _colorize("✓", _ANSI_GREEN)
    print(f" {check} {message}")
