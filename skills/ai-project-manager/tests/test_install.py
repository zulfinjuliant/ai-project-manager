import pytest

import install


def test_all_tools_use_three_folders(tmp_path):
    found = install.targets(["all"], tmp_path)
    assert sorted(str(p.parent.relative_to(tmp_path)).replace("\\", "/") for p in found) == [
        ".agents/skills", ".claude/skills", ".qoder/skills"]
    assert sum(len(t) for t in found.values()) == 9


def test_install_refuses_to_overwrite_without_force(tmp_path):
    dest = tmp_path / "s" / install.NAME
    assert install.install(dest, dry_run=True).startswith("would") and not dest.exists()
    install.install(dest)
    assert (dest / "SKILL.md").exists() and (dest / "scripts" / "calculate_cpm.py").exists()
    with pytest.raises(ValueError, match="--force"):
        install.install(dest)
    assert install.install(dest, force=True).startswith("installed")


def test_force_never_deletes_foreign_folders(tmp_path):
    dest = tmp_path / install.NAME
    dest.mkdir()
    (dest / "keep.txt").write_text("mine")
    with pytest.raises(ValueError, match="remove it yourself"):
        install.install(dest, force=True)
    assert (dest / "keep.txt").read_text() == "mine"


def test_never_copies_into_itself():
    with pytest.raises(ValueError, match="inside"):
        install.install(install.SOURCE / "x" / install.NAME)
