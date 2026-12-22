# Contributing

Issues and pull requests are welcome. For a change to how the flow works, open an issue first: [RATIONALE.md](plugins/sdd/docs/RATIONALE.md) lists options that were tried and turned down, with the evidence.

## Set up

You need Claude Code, Python 3.10 or newer, and `pytest` for the tests.

```
git clone https://github.com/hack0xield/claude-sdd-marketplace.git
```

## Try a change

- **In one session**, from any repo: `claude --plugin-dir <this repo>/plugins/<name>`, for example `plugins/sdd`. It wins over an installed copy, and edits apply after `/reload-plugins`, with no version bump.
- **The install flow**, without pushing: `claude plugin marketplace add <this repo>`, `claude plugin install <name>@claude-sdd`, `claude plugin details <name>`. Reset with `claude plugin marketplace remove claude-sdd`.
- **A skill-only plugin** (`architecture`, `ops`, `react`): check that Claude loads the skill for a task its description names, and doesn't for one it doesn't.

## Check

CI runs these on every push and pull request (`.github/workflows/validate.yml`):

```
claude plugin validate --strict .
claude plugin validate --strict plugins/<name>   # every plugin
pytest -q plugins/sdd/tests
pytest -q scripts/tests
```

## Rules

- **Everything a plugin uses lives in its `plugins/<name>/` folder.** Only that folder is copied on install. Component paths start with `./`, symlinks to outside files are skipped, and Git LFS is not used.
- **Scripts use stdlib Python 3.10.** No third-party imports and no `tomllib`. They find the user's repo with `git rev-parse --show-toplevel` from the working directory, never from `__file__`.
- **No state in the plugin folder:** its path changes on every update. Keep state in the user's git dir or in `${CLAUDE_PLUGIN_DATA}`.
- **Skill, agent and command text names only `bin/` commands and the plugin's docs,** never a project's own command or path. Values a repo sets come from `.claude/sdd.json` keys.
- **Doc IDs are stable.** User repos cite `conventions <n.n>` and `R-n`. Never renumber them: mark a removed item *Dropped* and add new ones at the end of their section (conventions 2.2, 2.3).
- **No personal data** in files or commits. The author is `hack0xield`. The default time zone is UTC.
- **Skills in the skill-only plugins describe a pattern, not one project.** They read a project's own names and decisions from its `CLAUDE.md`, and the project wins. Keep their descriptions narrow: every installed skill's description is loaded in each session.
- **Copied third-party content** keeps its license and credit next to it, with the source commit and what changed (`plugins/react/skills/performance/LICENSE`). Copy only content whose license allows it.
- **Never rename a plugin or the marketplace:** installed copies would break.

## Release

Each plugin is released on its own. Its `version` lives only in `plugins/<name>/.claude-plugin/plugin.json`, and users get a new copy only when it changes. A plugin at `0.0.0` has never been released.

1. While you work, add each user-visible change under `## Unreleased` at the top of that plugin's `CHANGELOG.md`.
2. Pick the bump. A removed or renamed `sdd.json` field is a major bump, a new skill or adapter a minor bump, and a fix a patch. Before 1.0, a breaking change is a minor bump. A plugin's first release is a minor bump, to 0.1.0.
3. From a clean, up-to-date `main`, run the release script with a Python that has `pytest`:

   ```
   python3 scripts/release.py sdd minor --dry-run   # every check, nothing written
   python3 scripts/release.py sdd minor             # or patch, major, or an explicit X.Y.Z
   ```

   The first argument is the plugin's name. It refuses a plugin that `marketplace.json` doesn't list, and refuses to run on a dirty tree, off `main`, behind `origin/main`, with an empty `## Unreleased` section, with a version not higher than the current one, or with a tag that already exists. It runs the checks above for that plugin, sets `version`, renames `## Unreleased` to `## <version> (<UTC date>)`, commits `Release <name> <version>` and tags `<name>--v<version>`. Other plugins don't change. Then it asks before pushing the commit and the tag together. With `--no-push`, or if you answer no, it pushes nothing and prints how to push or undo the release.

## Roll back a bad release

Roll forward: never delete a pushed tag or force-push `main`. Users who already updated keep their cached copy, so rewriting history does not take a release back. It only breaks pins to the tag and clones that track `main`.

1. `git revert <commit>` the bad change on `main`. To return the plugin to the last good release as a whole, revert that plugin's commits between the two tags except the bad release's own `Release <name>` commit, and keep the changelog as released:

   ```
   git revert --no-commit $(git rev-list <name>--v<good>..<name>--v<bad>~1 -- plugins/<name>)
   git checkout HEAD -- plugins/<name>/CHANGELOG.md
   ```

   The path limit leaves other plugins' changes alone. Check `git status` before committing: a commit that also touched files outside the plugin is reverted whole.

   `version` stays at the bad release, so the fix ships as a higher version than anything users have installed.
2. Under `## Unreleased`, say what was reverted and why, then `git commit`.
3. Release a patch: `python3 scripts/release.py <name> patch`.

Until the fix is out, a user can pin `ref` to the last good tag on the marketplace source in their `.claude/settings.json` (see the root README, "Update and pin").

## License

By contributing, you agree that your contribution is licensed under the [MIT License](LICENSE).
