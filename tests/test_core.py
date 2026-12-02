"""Tests for ccenv core. Every test runs in its own temporary folder,
so the real ~/.claude and ~/.ccenv are never touched."""
import json

import pytest

from ccenv import core

DEVOPS_FILES = {
    "CLAUDE.md",
    "mcp.json",
    "skills/terraform/SKILL.md",
    "skills/jenkins-pipelines/SKILL.md",
}
FRONTEND_FILES = {
    "CLAUDE.md",
    "mcp.json",
    "skills/react-conventions/SKILL.md",
    "skills/a11y-check/SKILL.md",
}


@pytest.fixture
def paths(tmp_path, monkeypatch):
    """A fresh, initialized ccenv inside a temp folder."""
    # Tokens set in the developer's own shell must not leak into tests.
    monkeypatch.delenv("JENKINS_TOKEN", raising=False)
    monkeypatch.delenv("FIGMA_TOKEN", raising=False)
    p = core.Paths(home=tmp_path / "ccenv-home", claude=tmp_path / "claude")
    core.init(p)
    return p


def files_in(folder):
    """All files under a folder, as relative paths."""
    if not folder.exists():
        return set()
    return {str(f.relative_to(folder)) for f in folder.rglob("*") if f.is_file()}


def test_init_does_not_overwrite_existing_secrets(paths):
    paths.secrets.write_text("JENKINS_TOKEN=my-real-token\n")
    core.init(paths)
    assert paths.secrets.read_text() == "JENKINS_TOKEN=my-real-token\n"


def test_apply_writes_exactly_the_profile(paths):
    core.apply(paths, "devops")
    assert files_in(paths.claude) == DEVOPS_FILES


def test_apply_fills_secret_and_restricts_permissions(paths):
    core.apply(paths, "devops")
    mcp_file = paths.claude / "mcp.json"
    mcp = json.loads(mcp_file.read_text())
    assert mcp["mcpServers"]["jenkins"]["env"]["JENKINS_TOKEN"] == "fake-jenkins-token-123"
    assert mcp_file.stat().st_mode & 0o777 == 0o600


def test_switch_leaves_nothing_from_previous_profile(paths):
    core.apply(paths, "devops")
    core.apply(paths, "frontend")
    assert files_in(paths.claude) == FRONTEND_FILES
    assert "jenkins" not in (paths.claude / "mcp.json").read_text()


def test_switching_back_and_forth_does_not_accumulate(paths):
    for profile in ["devops", "frontend", "devops", "frontend"]:
        core.apply(paths, profile)
    assert files_in(paths.claude) == FRONTEND_FILES


def test_user_files_survive_switching(paths):
    my_skill = paths.claude / "skills" / "my-notes" / "SKILL.md"
    my_skill.parent.mkdir(parents=True)
    my_skill.write_text("mine")
    core.apply(paths, "devops")
    core.apply(paths, "frontend")
    assert my_skill.read_text() == "mine"


def test_existing_user_file_is_backed_up_not_deleted(paths):
    paths.claude.mkdir()
    (paths.claude / "CLAUDE.md").write_text("my own instructions")
    result = core.apply(paths, "devops")
    assert result["backed_up"] == ["CLAUDE.md"]
    backups = list(paths.backup.rglob("CLAUDE.md"))
    assert len(backups) == 1
    assert backups[0].read_text() == "my own instructions"


def test_missing_secret_stops_before_changing_anything(paths):
    core.apply(paths, "devops")
    paths.secrets.write_text("")  # no tokens at all
    with pytest.raises(core.CcenvError, match="FIGMA_TOKEN"):
        core.apply(paths, "frontend")
    assert files_in(paths.claude) == DEVOPS_FILES
    assert core.status(paths)["active"] == "devops"


def test_environment_variable_overrides_secrets_file(paths, monkeypatch):
    monkeypatch.setenv("JENKINS_TOKEN", "from-env")
    core.apply(paths, "devops")
    assert "from-env" in (paths.claude / "mcp.json").read_text()


def test_unknown_profile_is_a_clear_error(paths):
    with pytest.raises(core.CcenvError, match="no profile named 'nope'"):
        core.apply(paths, "nope")