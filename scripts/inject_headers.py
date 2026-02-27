#!/usr/bin/env python3
"""Prepare docs/ for Confluence publishing by copying to a staging directory
with mark metadata headers injected. Source files are never modified.

The directory structure defines the page hierarchy:
  - docs/index.md is the root page
  - Each subdirectory's index.md becomes a parent page
  - Other .md files in a directory are children of that directory's index.md
  - If a directory has no index.md, its files are children of the nearest
    ancestor index.md

Usage:
    python scripts/inject_headers.py [--dry-run] [--output-dir DIR]

Environment variables (set in .env):
    CONFLUENCE_SPACE   -- Confluence space key (required, e.g. ~Ricky_Wong)
    CONFLUENCE_PARENT  -- Parent page title for the root page (optional)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

HEADER_PATTERN = re.compile(r"^<!-- (?:Space|Parent|Title|Label): .* -->\n")
DEFAULT_STAGE_DIR = ".confluence-stage"
PUBLISH_ORDER_FILENAME = ".publish-order.txt"


def strip_headers(content: str) -> str:
    """Remove existing mark metadata headers from file content.

    Args:
        content: Raw file content

    Returns:
        Content with leading mark headers and trailing blank lines removed
    """
    lines = content.splitlines(keepends=True)
    idx = 0
    while idx < len(lines) and HEADER_PATTERN.match(lines[idx]):
        idx += 1
    while idx < len(lines) and lines[idx].strip() == "":
        idx += 1
    return "".join(lines[idx:])


def title_from_content(content: str, fallback_name: str) -> str:
    """Derive a Confluence page title from file content.

    Uses the first H1 heading if present, otherwise derives from filename.

    Args:
        content: Markdown content (headers already stripped)
        fallback_name: Filename stem to use if no H1 found

    Returns:
        Page title string
    """
    for line in content.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback_name.replace("-", " ").replace("_", " ").title()


def build_header(title: str, space: str, parent: str | None) -> str:
    """Build the mark metadata header block.

    Args:
        title: Page title for Confluence
        space: Confluence space key
        parent: Parent page title, or None for no parent

    Returns:
        Header block string with trailing blank line
    """
    lines = [f"<!-- Space: {space} -->"]
    if parent:
        lines.append(f"<!-- Parent: {parent} -->")
    lines.append(f"<!-- Title: {title} -->")
    return "\n".join(lines) + "\n\n"


def _build_title_map(
    docs_dir: Path,
    md_files: list[Path],
) -> dict[Path, str]:
    """Build a mapping from file path to Confluence page title.

    Args:
        docs_dir: Root docs directory
        md_files: All markdown files to process

    Returns:
        Dict mapping each file's absolute path to its title
    """
    titles: dict[Path, str] = {}
    for md_file in md_files:
        content = strip_headers(md_file.read_text(encoding="utf-8"))
        titles[md_file] = title_from_content(content, md_file.stem)
    return titles


def _find_parent_title(
    md_file: Path,
    docs_dir: Path,
    root_index: Path,
    title_map: dict[Path, str],
    external_parent: str,
) -> str | None:
    """Determine the parent page title for a given file.

    Hierarchy rules:
      - docs/index.md -> external_parent (from CONFLUENCE_PARENT env var) or None
      - docs/foo.md -> title of docs/index.md
      - docs/sub/index.md -> title of docs/index.md
      - docs/sub/bar.md -> title of docs/sub/index.md
      - If docs/sub/index.md doesn't exist, falls back to docs/index.md

    Args:
        md_file: The file to find a parent for
        docs_dir: Root docs directory
        root_index: Path to docs/index.md
        title_map: Pre-computed file -> title mapping
        external_parent: CONFLUENCE_PARENT env var value

    Returns:
        Parent page title, or None for root with no external parent
    """
    parent_file = _find_parent_file(md_file, docs_dir, root_index)
    if parent_file is None:
        # Root page: use optional external parent, else None (space root)
        return external_parent or None

    # Non-root page: parent is another staged markdown file (usually an index.md).
    return title_map[parent_file]


def _find_parent_file(md_file: Path, docs_dir: Path, root_index: Path) -> Path | None:
    """Determine the parent markdown file (within docs/) for a given file.

    Returns:
        - None for docs/index.md (root)
        - A Path to an existing index.md within docs/ for all other pages
    """
    if md_file == root_index:
        return None

    if md_file.name == "index.md":
        # Subdirectory index -> parent is the nearest ancestor index.md
        parent_dir = md_file.parent.parent
    else:
        # Regular file -> parent is index.md in same directory
        parent_dir = md_file.parent

    # Walk up looking for an index.md.
    # NOTE: Do not use path ordering (>=, <=) here — pathlib ordering is
    # lexicographic, not "is descendant of", and can break hierarchy logic.
    while parent_dir == docs_dir or docs_dir in parent_dir.parents:
        candidate = parent_dir / "index.md"
        if candidate.exists():
            return candidate
        parent_dir = parent_dir.parent

    # Should not happen if docs/index.md exists, but fall back to root index.
    return root_index


def _build_publish_order(
    docs_dir: Path,
    md_files: list[Path],
    root_index: Path,
) -> list[Path]:
    """Return a deterministic parent-before-children publish order."""

    def rel_key(p: Path) -> str:
        return p.relative_to(docs_dir).as_posix()

    parent_map: dict[Path, Path | None] = {}
    children: dict[Path, list[Path]] = defaultdict(list)

    for f in md_files:
        parent = _find_parent_file(f, docs_dir, root_index)
        parent_map[f] = parent
        if parent is not None:
            children[parent].append(f)

    for p in list(children.keys()):
        children[p].sort(key=rel_key)

    ordered: list[Path] = []
    visited: set[Path] = set()

    def dfs(node: Path) -> None:
        if node in visited:
            return
        visited.add(node)
        ordered.append(node)
        for c in children.get(node, []):
            dfs(c)

    # Root first, then any stragglers (defensive)
    dfs(root_index)
    for f in sorted(md_files, key=rel_key):
        dfs(f)

    return ordered


def main() -> None:
    """Copy docs/ to staging directory with mark headers injected."""
    parser = argparse.ArgumentParser(
        description="Stage docs/ with mark metadata headers (source files untouched)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be done without writing files",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_STAGE_DIR,
        help=f"Staging directory (default: {DEFAULT_STAGE_DIR})",
    )
    args = parser.parse_args()

    space = os.environ.get("CONFLUENCE_SPACE", "")
    if not space:
        print("ERROR: CONFLUENCE_SPACE not set. Add it to .env", file=sys.stderr)
        sys.exit(1)

    external_parent = os.environ.get("CONFLUENCE_PARENT", "")

    repo_root = Path(__file__).resolve().parent.parent
    docs_dir = repo_root / "docs"
    stage_dir = repo_root / args.output_dir

    if not docs_dir.exists():
        print(f"ERROR: {docs_dir} not found", file=sys.stderr)
        sys.exit(1)

    md_files = sorted(docs_dir.rglob("*.md"))
    if not md_files:
        print("No .md files found in docs/", file=sys.stderr)
        sys.exit(1)

    root_index = docs_dir / "index.md"
    if not root_index.exists():
        print(
            "ERROR: docs/index.md not found -- this is the root page",
            file=sys.stderr,
        )
        sys.exit(1)

    title_map = _build_title_map(docs_dir, md_files)
    root_title = title_map[root_index]
    publish_order = _build_publish_order(docs_dir, md_files, root_index)

    print(f"Space:  {space}")
    print(f"Parent: {external_parent or '(space root)'}")
    print(f"Root:   {root_title} (docs/index.md)")
    print(f"Stage:  {stage_dir}")
    print("---")

    if not args.dry_run:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)
        stage_dir.mkdir(parents=True)

        # Write deterministic publish order manifest (relative paths under docs/)
        manifest_path = stage_dir / PUBLISH_ORDER_FILENAME
        manifest_lines = [
            p.relative_to(docs_dir).as_posix() for p in publish_order if p.suffix == ".md"
        ]
        manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    for md_file in md_files:
        rel = md_file.relative_to(docs_dir)
        content = md_file.read_text(encoding="utf-8")
        clean = strip_headers(content)

        title = title_map[md_file]
        page_parent = _find_parent_title(
            md_file, docs_dir, root_index, title_map, external_parent
        )

        header = build_header(title, space, page_parent)
        staged_content = header + clean

        if args.dry_run:
            print(f"WOULD STAGE: {rel}")
            print(f"  Title:  {title}")
            print(f"  Parent: {page_parent or '(none)'}")
        else:
            out_path = stage_dir / rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(staged_content, encoding="utf-8")
            print(f"STAGED: {rel}")

    print("---")
    print(f"Processed {len(md_files)} file(s)")

    if not args.dry_run:
        print(f"Staged files ready at: {stage_dir}")
        print(f"Publish order manifest: {stage_dir / PUBLISH_ORDER_FILENAME}")


if __name__ == "__main__":
    main()
