# claude-sdd marketplace: agent map

One marketplace (`claude-sdd`) with several plugins, each in `plugins/<name>/`. Consumers install `<name>@claude-sdd`.
- `sdd`: the spec-driven flow (skills, agents, command, hook, `bin/` scripts).
- `architecture`, `ops`, `react`: skills only, which Claude loads on its own when a task matches (`onion`, `docker-compose`, `performance`). Each is a generalized copy of a skill a project used; the project keeps its own copy, and nothing syncs them.

## Layout
- `.claude-plugin/marketplace.json`: the catalog. Each entry's `name` equals its `plugin.json` `name`. No `version` and no `engines` here.
- `plugins/<name>/`: everything that plugin uses, with its own `README.md` and `CHANGELOG.md`. An installed plugin is copied to `~/.claude/plugins/cache/`, and files outside its folder are not copied. Only `plugin.json` goes in `.claude-plugin/`. Components sit in the default folders: `skills/`, `agents/`, `commands/`, `hooks/hooks.json`.
- `plugins/sdd/` also has:
  - `bin/sdd-*`: thin launchers, on the Bash tool's PATH. `lib/sdd/`: the Python code, with `adapters/`.
  - `docs/`, `templates/`, `tests/`.
- `scripts/release.py` (tests in `scripts/tests/`): the release script, not shipped.
- `site/`: the catalog site, built from every plugin in the catalog; not shipped.
- Visitor docs, not shipped: root `README.md` (landing page), `docs/getting-started.md` (sdd: install to first merge), `CONTRIBUTING.md` (develop, check, release). A change to a component, a plugin, the install steps or the flow's steps updates them in the same change.

## Commands
- Validate: `claude plugin validate --strict .` and `claude plugin validate --strict plugins/<name>` for each plugin.
- Test: `pytest -q plugins/sdd/tests` and `pytest -q scripts/tests`.
- Try in one session from a consumer repo: `claude --plugin-dir <path>/plugins/<name>`; edits apply on `/reload-plugins`, no version bump. It wins over an installed copy.
- Try the install flow without pushing: `claude plugin marketplace add <path to this repo>`, `claude plugin install <name>@claude-sdd`, `claude plugin details <name>`; reset with `claude plugin marketplace remove claude-sdd`.

## Rules
- **Never commit, tag or push until the owner asks in the current message.**
- **No personal data.** Author is `hack0xield`; never a real name or a personal email, in files or commits. No default time zone but UTC.
- **Scripts are stdlib Python ≥ 3.10.** No third-party imports, no `tomllib`. Find the consumer repo with `git rev-parse --show-toplevel` from the working directory, never from `__file__`.
- **Skill, agent and command text names only `bin/` commands and docs**, never a project's command or path. A skill-only plugin describes a pattern, with the file names it proposes (`deploy.sh`, `domain/`); it reads a project's own names from that project's `CLAUDE.md`, and the project's decisions win. `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_DATA}` are substituted in skill, agent and command text and in `hooks.json`, but are not set inside the Bash tool.
- **No state in the plugin folder.** `${CLAUDE_PLUGIN_ROOT}` changes on every update; keep state in the consumer repo's git dir or in `${CLAUDE_PLUGIN_DATA}`.
- Component paths start with `./` and stay inside the plugin. Symlinks to outside files are skipped. No Git LFS.
- Never rename a plugin or the marketplace once installed (a rename needs a `renames` map).
- **Copied third-party content** keeps its license and credit next to it (`plugins/react/skills/performance/LICENSE`: source, commit, what changed). Copy only content whose license allows it.

## Release
Each plugin is released on its own. `version` lives in `plugins/<name>/.claude-plugin/plugin.json` only; consumers get a new copy only when it changes. Changes collect under `## Unreleased` in `plugins/<name>/CHANGELOG.md`. A plugin at `0.0.0` has never been released.
1. Pick the bump: a `sdd.json` field removed or renamed is major (minor before 1.0), a new skill or adapter minor, a fix patch. A skill-only plugin's first release is `minor` (0.1.0).
2. `python3 scripts/release.py <name> <patch|minor|major|X.Y.Z>` checks, bumps, dates the changelog, commits, tags `<name>--v<version>` and asks before pushing. It commits and pushes, so run it only when the owner asks in the current message; `--dry-run` writes nothing.
3. Roll back by rolling forward: revert on `main`, note it under `## Unreleased`, release a patch. Never delete a pushed tag or force-push `main`.
