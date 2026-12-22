# claude-sdd marketplace: agent map

One marketplace (`claude-sdd`) with one plugin (`sdd`, in `plugins/sdd/`). Consumers install `sdd@claude-sdd`.

## Layout
- `.claude-plugin/marketplace.json`: the catalog. Each entry's `name` equals its `plugin.json` `name`. No `version` and no `engines` here.
- `plugins/sdd/`: everything the plugin uses. An installed plugin is copied to `~/.claude/plugins/cache/`, and files outside its folder are not copied. Only `plugin.json` goes in `.claude-plugin/`.
  - `skills/`, `agents/`, `commands/`, `hooks/hooks.json`: components in the default folders.
  - `bin/sdd-*`: thin launchers, on the Bash tool's PATH. `lib/sdd/`: the Python code, with `adapters/`.
  - `docs/`, `templates/`, `tests/`, `README.md`, `CHANGELOG.md`.
- `scripts/release.py` (tests in `scripts/tests/`): the release script, not shipped.
- Visitor docs, not shipped: root `README.md` (landing page), `docs/getting-started.md` (install to first merge), `CONTRIBUTING.md` (develop, check, release). A change to a component, the install steps or the flow's steps updates them in the same change.

## Commands
- Validate: `claude plugin validate --strict .` and `claude plugin validate --strict plugins/sdd`.
- Test: `pytest -q plugins/sdd/tests` and `pytest -q scripts/tests`.
- Try in one session from a consumer repo: `claude --plugin-dir <path>/plugins/sdd`; edits apply on `/reload-plugins`, no version bump. It wins over an installed copy.
- Try the install flow without pushing: `claude plugin marketplace add <path to this repo>`, `claude plugin install sdd@claude-sdd`, `claude plugin details sdd`; reset with `claude plugin marketplace remove claude-sdd`.

## Rules
- **Never commit, tag or push until the owner asks in the current message.**
- **No personal data.** Author is `hack0xield`; never a real name or a personal email, in files or commits. No default time zone but UTC.
- **Scripts are stdlib Python ≥ 3.10.** No third-party imports, no `tomllib`. Find the consumer repo with `git rev-parse --show-toplevel` from the working directory, never from `__file__`.
- **Skill, agent and command text names only `bin/` commands and docs**, never a project's command or path. `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` are substituted in skill, agent and command text and in `hooks.json`, but are not set inside the Bash tool.
- **No state in the plugin folder.** `${CLAUDE_PLUGIN_ROOT}` changes on every update; keep state in the consumer repo's git dir or in `${CLAUDE_PLUGIN_DATA}`.
- Component paths start with `./` and stay inside the plugin. Symlinks to outside files are skipped. No Git LFS.
- Never rename the plugin or the marketplace once installed (a rename needs a `renames` map).

## Release
`version` lives in `plugins/sdd/.claude-plugin/plugin.json` only; consumers get a new copy only when it changes. Changes collect under `## Unreleased` in `plugins/sdd/CHANGELOG.md`.
1. Pick the bump: a `sdd.json` field removed or renamed is major (minor before 1.0), a new skill or adapter minor, a fix patch.
2. `python3 scripts/release.py <patch|minor|major|X.Y.Z>` checks, bumps, dates the changelog, commits, tags `sdd--v<version>` and asks before pushing. It commits and pushes, so run it only when the owner asks in the current message; `--dry-run` writes nothing.
3. Roll back by rolling forward: revert on `main`, note it under `## Unreleased`, release a patch. Never delete a pushed tag or force-push `main`.
