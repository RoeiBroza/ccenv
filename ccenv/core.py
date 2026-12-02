"""Core logic for ccenv. No printing here: cli.py talks to the user."""
import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# The example profiles that ship with the tool (in the repo).
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "example_profiles"

SECRETS_TEMPLATE = """\
# ccenv secrets. This file is NOT versioned. Keep it private.
# Format: NAME=value
JENKINS_TOKEN=fake-jenkins-token-123
FIGMA_TOKEN=fake-figma-token-456
"""

# Matches placeholders like ${JENKINS_TOKEN}
PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


class CcenvError(Exception):
    """An expected problem we can explain to the user in one line."""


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


# ---------- init ----------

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


# ---------- state: what we wrote last time ----------

def load_state(paths: Paths) -> dict:
    if paths.state.exists():
        return json.loads(paths.state.read_text())
    return {"active": None, "managed": []}


def save_state(paths: Paths, state: dict) -> None:
    paths.state.write_text(json.dumps(state, indent=2) + "\n")


# ---------- secrets ----------

def load_secrets(paths: Paths) -> dict[str, str]:
    """Read NAME=value lines from secrets.env. Lines starting with # are comments."""
    secrets = {}
    if paths.secrets.exists():
        for line in paths.secrets.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            secrets[name.strip()] = value.strip()
    return secrets


def fill_secrets(text: str, secrets: dict[str, str]) -> tuple[str, list[str]]:
    """Replace ${NAME} with its value. Environment variables win over the file.
    Returns the filled text and a list of names that had no value."""
    missing = []

    def replace(match):
        name = match.group(1)
        value = os.environ.get(name) or secrets.get(name)
        if value is None:
            missing.append(name)
            return match.group(0)
        # json.dumps escapes quotes/backslashes so the JSON stays valid.
        return json.dumps(value)[1:-1]

    return PLACEHOLDER.sub(replace, text), sorted(set(missing))


# ---------- apply ----------

def list_profiles(paths: Paths) -> list[str]:
    if not paths.profiles.is_dir():
        return []
    return sorted(p.name for p in paths.profiles.iterdir() if p.is_dir())


def items_in_profile(profile_dir: Path) -> list[str]:
    """What this profile puts into ~/.claude, as paths relative to it."""
    items = []
    if (profile_dir / "CLAUDE.md").is_file():
        items.append("CLAUDE.md")
    skills = profile_dir / "skills"
    if skills.is_dir():
        items += [f"skills/{p.name}" for p in sorted(skills.iterdir()) if p.is_dir()]
    if (profile_dir / "mcp.json").is_file():
        items.append("mcp.json")
    return items


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def apply(paths: Paths, profile: str) -> dict:
    """Make ~/.claude match the profile. Returns what was removed/backed up/written."""
    profile_dir = paths.profiles / profile
    if not profile_dir.is_dir():
        available = ", ".join(list_profiles(paths)) or "none (run 'ccenv init')"
        raise CcenvError(f"no profile named '{profile}'. Available: {available}")

    items = items_in_profile(profile_dir)

    # 1. Prepare mcp.json in memory first. If a secret is missing we stop
    #    here, before touching ~/.claude, so a failed apply changes nothing.
    mcp_text = None
    if "mcp.json" in items:
        raw = (profile_dir / "mcp.json").read_text()
        mcp_text, missing = fill_secrets(raw, load_secrets(paths))
        if missing:
            raise CcenvError(
                f"missing secrets: {', '.join(missing)}. "
                f"Add them to {paths.secrets} or set them as environment variables."
            )

    state = load_state(paths)

    # 2. Remove everything the previous apply wrote, and nothing else.
    removed = []
    for rel in state["managed"]:
        target = paths.claude / rel
        if target.exists() or target.is_symlink():
            remove(target)
            removed.append(rel)

    # 3. Anything still in our way belongs to the user: back it up, don't delete.
    backed_up = []
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for rel in items:
        target = paths.claude / rel
        if target.exists() or target.is_symlink():
            dest = paths.backup / stamp / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(dest))
            backed_up.append(rel)

    # 4. Record what we are about to write BEFORE writing it, so a crash
    #    halfway still leaves a state file that knows what to clean up.
    save_state(paths, {"active": profile, "managed": items})

    # 5. Write the new profile.
    (paths.claude / "skills").mkdir(parents=True, exist_ok=True)
    for rel in items:
        src = profile_dir / rel
        dst = paths.claude / rel
        if rel == "mcp.json":
            dst.write_text(mcp_text)
            dst.chmod(0o600)  # it now contains real tokens
        elif src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)

    return {"removed": removed, "backed_up": backed_up, "written": items}


# ---------- status ----------

def status(paths: Paths) -> dict:
    return load_state(paths)