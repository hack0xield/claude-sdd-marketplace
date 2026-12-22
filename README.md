# claude-sdd marketplace

A Claude Code plugin marketplace with one plugin, `sdd` (Spec-Driven Development harness, `plugins/sdd/`). Install ID: `sdd@claude-sdd`.

## Install in a project

The repo is public and MIT-licensed ([LICENSE](LICENSE)); installing needs no GitHub credentials.

1. Declare the marketplace and install at project scope, from the project's root:

   ```
   claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
   claude plugin install sdd@claude-sdd --scope project
   ```
2. Commit the `.claude/settings.json` these write (`extraKnownMarketplaces` and `enabledPlugins`).
3. Every other clone runs the `install` line once: a plugin enabled only in project settings is not fetched.
4. In a new Claude Code session, run `/sdd:init` once: it writes `.claude/sdd.json` and the repo's sdd files, and gives the `CLAUDE.md` and permissions snippets to add.

Set `CLAUDE_CODE_PLUGIN_KEEP_MARKETPLACE_ON_FAILURE=1` to keep the last checkout when GitHub can't be reached.

## Update

Auto-update is off for this marketplace. To update: `claude plugin update sdd@claude-sdd`, then `/reload-plugins`. A project that must not move pins `ref` to a release tag (`sdd--v<version>`) on its marketplace source.

## Develop

See `CLAUDE.md`.
