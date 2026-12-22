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

1. Bump the version. A removed or renamed `sdd.json` field is a major bump, a new skill or adapter a minor bump, and a fix a patch. Before 1.0, a breaking change is a minor bump.
2. Move the `Unreleased` entries in `plugins/sdd/CHANGELOG.md` under the new version and date.
3. Commit, tag `sdd--v<version>`, and push the commit and the tag.

## License

By contributing, you agree that your contribution is licensed under the [MIT License](LICENSE).
