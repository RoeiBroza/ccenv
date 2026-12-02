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


def cmd_init(paths: core.Paths, args) -> None:
    created = core.init(paths)
    if created:
        for item in created:
            print(f"created {item}")
    else:
        print(f"already initialized at {paths.home}")


def cmd_apply(paths: core.Paths, args) -> None:
    result = core.apply(paths, args.profile)
    for rel in result["removed"]:
        print(f"  removed    {rel}")
    for rel in result["backed_up"]:
        print(f"  backed up  {rel}  (to {paths.backup})")
    for rel in result["written"]:
        print(f"  wrote      {rel}")
    print(f"active profile: {args.profile}")


def cmd_status(paths: core.Paths, args) -> None:
    state = core.status(paths)
    if state["active"] is None:
        print("no active profile")
        return
    print(f"active profile: {state['active']}")
    print(f"files managed by ccenv in {paths.claude}:")
    for rel in state["managed"]:
        print(f"  {rel}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ccenv", description="Switch Claude Code setups.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create ~/.ccenv with example profiles")
    p.set_defaults(func=cmd_init)

    # apply and switch do the same thing: clean out the old profile, write the new one.
    for name in ("apply", "switch"):
        p = sub.add_parser(name, help="make ~/.claude match a profile")
        p.add_argument("profile", help="profile name, e.g. devops")
        p.set_defaults(func=cmd_apply)

    p = sub.add_parser("status", help="show the active profile")
    p.set_defaults(func=cmd_status)

    args = parser.parse_args(argv)
    try:
        args.func(default_paths(), args)
    except core.CcenvError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())