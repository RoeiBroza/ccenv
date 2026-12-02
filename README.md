# ccenv

A small command-line tool that switches Claude Code between setups ("profiles").
Each profile decides what goes into `~/.claude/`: the `CLAUDE.md` instruction file,
the `skills/` folders, and `mcp.json`.

Target: Linux (developed on Ubuntu under WSL). Python 3.10+.

## Quick start (under 5 minutes)

```bash
git clone https://github.com/RoeiBroza/ccenv.git
cd ccenv
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

ccenv init              # creates ~/.ccenv with two example profiles and a secrets file
ccenv apply devops      # ~/.claude now has the devops setup
ccenv switch frontend   # devops is removed, frontend is written
ccenv status            # shows the active profile and the files ccenv manages
```

To try it without touching your real `~/.claude`, point it at a sandbox first:

```bash
export CCENV_HOME=/tmp/demo/ccenv CLAUDE_DIR=/tmp/demo/claude
```

## How it works

```
~/.ccenv/
├── profiles/        one folder per profile (safe to keep in git, no secrets)
│   ├── devops/      CLAUDE.md, skills/, mcp.json
│   └── frontend/
├── secrets.env      API tokens as NAME=value, permissions 600, never versioned
├── state.json       the active profile and the exact files ccenv wrote
└── backup/          your own files that were in the way, moved here, never deleted
```

- A profile folder mirrors what ends up in `~/.claude/`. To make a new profile, copy a folder and edit it.
- `mcp.json` in a profile uses placeholders like `${JENKINS_TOKEN}`. On apply they are filled from
  environment variables first, then from `secrets.env`. If one is missing, nothing is changed.
- `apply` and `switch` are the same command: remove exactly what the last apply wrote
  (listed in `state.json`), then write the new profile. Files you added yourself are never deleted.

## Secrets

Edit `~/.ccenv/secrets.env` and replace the fake example tokens:

```
JENKINS_TOKEN=your-real-token
FIGMA_TOKEN=your-real-token
```

## Running the tests

```bash
pip install pytest
pytest -v
```

Every test runs against temporary folders, never your real `~/.claude`.
CI runs them on every push (`.github/workflows/ci.yml`).

## Design notes

See [DESIGN.md](DESIGN.md).
