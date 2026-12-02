# ccenv: design notes

## 1. State: what apply writes, removes, and leaves alone

ccenv keeps one file, `~/.ccenv/state.json`, with the active profile and the exact
list of paths it wrote into `~/.claude` (for example `skills/terraform`).
`apply <profile>` runs in this order:

1. **Check first.** The profile must exist, and every `${SECRET}` in its `mcp.json`
   must have a value. The filled `mcp.json` is built in memory. If anything fails,
   ccenv stops here and `~/.claude` is untouched.
2. **Remove** every path listed in `state.json`, and nothing else.
3. **Back up** anything still sitting where the new profile wants to write. It is not
   ours, so it is moved to `~/.ccenv/backup/<timestamp>/` instead of being deleted.
4. **Record** the new list in `state.json`, *before* writing.
5. **Write** `CLAUDE.md`, each skill folder, and `mcp.json` (permissions 600).

Anything that is neither in the old list nor a target of the new profile is left alone.

**Example.** The user already has their own `skills/my-notes`.
`ccenv apply devops`: the state is empty, so nothing is removed and nothing is in the way.
It writes `CLAUDE.md`, `skills/jenkins-pipelines`, `skills/terraform`, `mcp.json` and records them.
`ccenv switch frontend`: those four are removed, then `CLAUDE.md`, `skills/a11y-check`,
`skills/react-conventions`, `mcp.json` are written. `my-notes` was never in the list,
so it is never touched. A test checks exactly this.

## 2. Switching cleanly

**Strategy: an ownership list.** ccenv deletes exactly what it wrote. I rejected two
alternatives:
- *Wipe `~/.claude` and rewrite it.* Simple, but destroys files the user added by hand.
- *Delete whatever the old profile contains.* Breaks if the profile was edited after it
  was applied: a skill removed from the profile would never be cleaned up.
  `state.json` records what was really written, not what the profile says today.

**What could go wrong:**
- *Crash halfway through writing.* That is why the state is saved before writing:
  the next apply still knows what to clean up. A crash while removing is harmless,
  because removal skips paths that are already gone.
- *The user edits a managed file* (for example tweaks the active `CLAUDE.md`).
  The next switch deletes that edit without warning. This is the biggest weakness (see 4).
- *Someone deletes `state.json`.* ccenv forgets what it owns, so the old files look like
  user files and get moved to `backup/` instead of deleted. Nothing is lost, but it is messy.
- An empty `skills/` folder can stay behind. Harmless.

The tests check the exact set of files after `devops -> frontend` and after switching
back and forth four times. To make sure the tests really catch this, I disabled the
removal step on purpose: the two switching tests failed immediately.

## 3. Secrets

Profile files hold placeholders like `${JENKINS_TOKEN}`, never values. Values come from:
1. an environment variable with that name, if set (handy for CI), otherwise
2. `~/.ccenv/secrets.env`: `NAME=value` lines, permissions 600 (owner only),
   outside the profiles folder and never committed.

**Why this is safer than the profile file:** profiles are made to be shared and kept in
git. Anything committed lives in the history and is copied to every clone, so a leaked
token is very hard to take back. `secrets.env` stays on one machine and only its owner
can read it. If a secret is missing, apply refuses before changing anything.

**Honest limits:** the token is still plain text on disk, and the final
`~/.claude/mcp.json` must contain it in plain text because Claude Code reads it there
(ccenv sets that file to 600 too). An OS keychain would be better on macOS or desktop
Linux, but WSL has no keychain service by default. GitHub's own `gh` tool printed
"credentials saved in plain text" in the same environment, for the same reason.

## Other decisions

| Decision | Why | Cost |
|---|---|---|
| A profile is a folder that mirrors `~/.claude` (no YAML) | Nothing new to learn, no dependencies | A skill shared by two profiles is stored twice |
| Copy, not symlink | `mcp.json` must be filled with secrets anyway; with symlinks, edits in `~/.claude` would silently change the versioned profile | Manual edits in `~/.claude` are lost on switch |
| `apply` and `switch` are one function | Both mean "make `~/.claude` match this profile" | None |
| Python standard library only | Nothing to install besides the tool | None |
| 10 tests, all on `core.py`, in temp folders | They cover what hurts a user if it breaks: leftovers, lost user files, leaked or missing secrets | The CLI output itself is not tested |

## 4. One thing I'd do differently with more time

**Detect edits before deleting.** Store a hash (a fingerprint) of every file ccenv writes
in `state.json`. On switch, if a file's fingerprint changed, the user edited it: move it to
`backup/` and warn, instead of deleting it. Today this is the one way ccenv can still
silently lose someone's work.

Smaller: the example profiles are found next to the source code, which only works with
`pip install -e .`. I would package them inside the Python package.

## Personal note

Before this exercise I had not worked with WSL, Python packaging, pytest or CI.
I started by drawing what should be on disk before and after each command, and the
code followed from that drawing.
