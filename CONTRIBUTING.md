# Contributing

Issues and pull requests are welcome. For a change to how the flow works, open an issue first: [RATIONALE.md](plugins/sdd/docs/RATIONALE.md) lists options that were tried and turned down, with the evidence.

## Set up

You need Claude Code, Python 3.10 or newer, and `pytest` for the tests.

```
git clone https://github.com/hack0xield/claude-sdd-marketplace.git
```

## Try a change

- **In one session**, from any repo that uses sdd: `claude --plugin-dir <this repo>/plugins/sdd`. It wins over an installed copy, and edits apply after `/reload-plugins`, with no version bump.
- **The install flow**, without pushing: `claude plugin marketplace add <this repo>`, `claude plugin install sdd@claude-sdd`, `claude plugin details sdd`. Reset with `claude plugin marketplace remove claude-sdd`.

## Check

CI runs these on every push and pull request (`.github/workflows/validate.yml`):

```
claude plugin validate --strict .
claude plugin validate --strict plugins/sdd
pytest -q plugins/sdd/tests
pytest -q scripts/tests
```

## Rules

- **Everything the plugin uses lives in `plugins/sdd/`.** Only that folder is copied on install. Component paths start with `./`, symlinks to outside files are skipped, and Git LFS is not used.
- **Scripts use stdlib Python 3.10.** No third-party imports and no `tomllib`. They find the user's repo with `git rev-parse --show-toplevel` from the working directory, never from `__file__`.
- **No state in the plugin folder:** its path changes on every update. Keep state in the user's git dir or in `${CLAUDE_PLUGIN_DATA}`.
- **Skill, agent and command text names only `bin/` commands and the plugin's docs,** never a project's own command or path. Values a repo sets come from `.claude/sdd.json` keys.
- **Doc IDs are stable.** User repos cite `conventions <n.n>` and `R-n`. Never renumber them: mark a removed item *Dropped* and add new ones at the end of their section (conventions 2.2, 2.3).
- **No personal data** in files or commits. The author is `hack0xield`. The default time zone is UTC.
- **Never rename the plugin or the marketplace:** installed copies would break.

## Release

`version` lives only in `plugins/sdd/.claude-plugin/plugin.json`. Users get a new copy only when it changes.

1. While you work, add each user-visible change under `## Unreleased` at the top of `plugins/sdd/CHANGELOG.md`.
2. Pick the bump. A removed or renamed `sdd.json` field is a major bump, a new skill or adapter a minor bump, and a fix a patch. Before 1.0, a breaking change is a minor bump.
3. From a clean, up-to-date `main`, run the release script with a Python that has `pytest`:

   ```
   python3 scripts/release.py minor --dry-run   # every check, nothing written
   python3 scripts/release.py minor             # or patch, major, or an explicit X.Y.Z
   ```

   It refuses to run on a dirty tree, off `main`, behind `origin/main`, with an empty `## Unreleased` section, with a version not higher than the current one, or with a tag that already exists. It runs the checks above, sets `version`, renames `## Unreleased` to `## <version> (<UTC date>)`, commits `Release sdd <version>` and tags `sdd--v<version>`. Then it asks before pushing the commit and the tag together. With `--no-push`, or if you answer no, it pushes nothing and prints how to push or undo the release.

## Roll back a bad release

Roll forward: never delete a pushed tag or force-push `main`. Users who already updated keep their cached copy, so rewriting history does not take a release back. It only breaks pins to the tag and clones that track `main`.

1. `git revert <commit>` the bad change on `main`. To return the plugin to the last good release as a whole, revert every commit between the two tags except the bad release's own `Release sdd` commit, and keep the changelog as released:

   ```
   git revert --no-commit sdd--v<good>..sdd--v<bad>~1
   git checkout HEAD -- plugins/sdd/CHANGELOG.md
   ```

   `version` stays at the bad release, so the fix ships as a higher version than anything users have installed.
2. Under `## Unreleased`, say what was reverted and why, then `git commit`.
3. Release a patch: `python3 scripts/release.py patch`.

Until the fix is out, a user can pin `ref` to the last good tag on the marketplace source in their `.claude/settings.json` (see the root README, "Update and pin").

## License

By contributing, you agree that your contribution is licensed under the [MIT License](LICENSE).
