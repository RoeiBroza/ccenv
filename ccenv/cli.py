"""Command-line entry point: parses the command and calls core."""
import argparse
import os
import sys
from pathlib import Path

from ccenv import core


def default_paths() -> core.Paths:
    # Env vars let you point the tool at a sandbox (handy for demos and tests).
    home = Path(os.environ.get("CCENV_HOME", Path.home() / ".ccenv"))
    claude = Path(os.environ.get("CLAUDE_DIR", Path.home() / ".claude"))
    return core.Paths(home=home, claude=claude)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ccenv", description="Switch Claude Code setups.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create ~/.ccenv with example profiles")

    args = parser.parse_args(argv)
    paths = default_paths()

    if args.command == "init":
        created = core.init(paths)
        if created:
            for item in created:
                print(f"created {item}")
        else:
            print(f"already initialized at {paths.home}")
    return 0


if __name__ == "__main__":
    sys.exit(main())