#!/usr/bin/env python3
"""Copy this skill into the skill folders of local AI coding agents. Standard library only.

  python install.py --tool codex                  # for your user account
  python install.py --tool all --project ./myrepo # for one project
  python install.py --tool all --dry-run          # show what would happen
"""
import argparse
import shutil
import sys
from pathlib import Path

NAME = "ai-project-manager"
# Checked against each tool's documentation in December 2026; see references/platforms.md.
FOLDERS = {"claude-code": ".claude/skills", "codex": ".agents/skills", "cursor": ".agents/skills",
           "grok": ".agents/skills", "opencode": ".agents/skills", "copilot": ".agents/skills",
           "openclaw": ".agents/skills", "windsurf": ".agents/skills", "qoder": ".qoder/skills"}
SOURCE = Path(__file__).resolve().parent.parent


def targets(tools, base):
    """Destination folder -> tools that read it."""
    out = {}
    for tool in FOLDERS if "all" in tools else tools:
        out.setdefault(base / FOLDERS[tool] / NAME, []).append(tool)
    return out


def is_this_skill(path):
    try:
        return f"\nname: {NAME}\n" in (path / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        return False


def install(dest, force=False, dry_run=False):
    """Return a status line. Raises ValueError rather than replacing anything unexpected."""
    if dest.resolve() == SOURCE:
        return f"already in place: {dest}"
    if SOURCE in dest.resolve().parents:
        raise ValueError(f"{dest} is inside the skill folder itself")
    if dest.exists() or dest.is_symlink():
        if dest.is_symlink() or not is_this_skill(dest):
            raise ValueError(f"{dest} exists and is not a plain copy of this skill; remove it yourself first")
        if not force:
            raise ValueError(f"{dest} already installed; add --force to replace it (edits there are lost)")
    if dry_run:
        return f"would install: {dest}"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(SOURCE, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "out"))
    return f"installed: {dest}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool", nargs="+", required=True, choices=[*FOLDERS, "all"])
    ap.add_argument("--project", help="install into this project folder instead of your home folder")
    ap.add_argument("--force", action="store_true", help="replace an earlier install of this skill")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    base = Path(a.project).expanduser() if a.project else Path.home()
    if a.project and not base.is_dir():
        sys.exit(f"ERROR: project folder not found: {base}")
    failed = False
    for dest, tools in targets(a.tool, base).items():
        try:
            print(f"{install(dest, a.force, a.dry_run)}  ({', '.join(tools)})")
        except (ValueError, OSError) as e:
            failed = True
            print(f"ERROR: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
