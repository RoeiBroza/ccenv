"""Core logic for ccenv. No printing here: cli.py talks to the user."""
import shutil
from dataclasses import dataclass
from pathlib import Path

# The example profiles that ship with the tool (in the repo).
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "example_profiles"

SECRETS_TEMPLATE = """\
# ccenv secrets. This file is NOT versioned. Keep it private.
# Format: NAME=value
JENKINS_TOKEN=fake-jenkins-token-123
FIGMA_TOKEN=fake-figma-token-456
"""


@dataclass
class Paths:
    """Where things live. Tests pass temp folders here instead of the real ones."""
    home: Path    # the tool's own folder, normally ~/.ccenv
    claude: Path  # the folder Claude Code reads, normally ~/.claude

    @property
    def profiles(self) -> Path:
        return self.home / "profiles"

    @property
    def secrets(self) -> Path:
        return self.home / "secrets.env"

    @property
    def state(self) -> Path:
        return self.home / "state.json"

    @property
    def backup(self) -> Path:
        return self.home / "backup"


def init(paths: Paths) -> list[str]:
    """Create the tool's folder. Safe to run twice: never overwrites anything."""
    created = []
    paths.home.mkdir(parents=True, exist_ok=True)

    if not paths.profiles.exists():
        shutil.copytree(EXAMPLES_DIR, paths.profiles)
        created.append(str(paths.profiles))

    if not paths.secrets.exists():
        paths.secrets.write_text(SECRETS_TEMPLATE)
        paths.secrets.chmod(0o600)  # only the owner can read or write
        created.append(str(paths.secrets))

    return created
