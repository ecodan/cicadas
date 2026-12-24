# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Spec-set hash: binds approvals and verdicts to the exact content that was reviewed."""

from __future__ import annotations

import hashlib
from pathlib import Path

PRODUCT_DOCS: tuple[str, ...] = ("prd.md", "ux.md", "tech-design.md", "approach.md", "tasks.md")
TECHNICAL_DOCS: tuple[str, ...] = ("technical-brief.md", "operator-experience.md", "tech-design.md", "approach.md", "tasks.md")
MIXED_DOCS: tuple[str, ...] = ("prd.md", "ux.md", "technical-brief.md", "operator-experience.md", "tech-design.md", "approach.md", "tasks.md")
EXTRA_HASHED: tuple[str, ...] = ("decisions.md", "consistency-findings.md", "lifecycle.json")
OPTIONAL_DOCS: frozenset[str] = frozenset({"operator-experience.md"})


def required_docs(build_type: str, profile: str | None) -> list[str]:
    """Documents the drafting plan must produce for a build type and profile."""
    if build_type == "tweak":
        return ["tweaklet.md"]
    if build_type == "bug":
        return ["buglet.md"]
    if build_type == "initiative":
        table: dict[str, tuple[str, ...]] = {"product": PRODUCT_DOCS, "technical": TECHNICAL_DOCS, "mixed": MIXED_DOCS}
        return list(table.get(profile or "product", PRODUCT_DOCS))
    raise ValueError(f"unknown build type {build_type!r}")


def normalize(data: bytes) -> bytes:
    """CRLF to LF and exactly one trailing newline."""
    text: str = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return (text.rstrip("\n") + "\n").encode("utf-8") if text.strip() else b""


def hashed_files(folder: Path, build_type: str, profile: str | None) -> list[Path]:
    names: list[str] = required_docs(build_type, profile)
    names += [n for n in EXTRA_HASHED if not (n == "consistency-findings.md" and build_type != "initiative")]
    return [folder / n for n in names if (folder / n).exists()]


def compute(folder: Path, build_type: str, profile: str | None) -> str:
    h = hashlib.sha256()
    for path in hashed_files(folder, build_type, profile):
        h.update(path.name.encode() + b"\0")
        h.update(normalize(path.read_bytes()))
        h.update(b"\0")
    return "sha256:" + h.hexdigest()


def file_hash(path: Path) -> str:
    return "sha256:" + hashlib.sha256(normalize(path.read_bytes())).hexdigest()
