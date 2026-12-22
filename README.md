# claude-sdd marketplace

A Claude Code plugin marketplace with one plugin, `sdd` (Spec-Driven Development harness, `plugins/sdd/`). Install ID: `sdd@claude-sdd`.

## Install in a project

The repo is private. Claude Code clones it with the machine's own git credentials and never prompts, so the SSH key must be loaded in `ssh-agent`.

1. Declare the marketplace and install at project scope, from the project's root:

   ```
   claude plugin marketplace add git@github-as-anon:hack0xield/claude-sdd-marketplace.git --scope project
   claude plugin install sdd@claude-sdd --scope project
   ```
2. Commit the `.claude/settings.json` these write (`extraKnownMarketplaces` and `enabledPlugins`).
3. Every other clone runs the `install` line once: a plugin enabled only in project settings is not fetched.

On a machine without the `github-as-anon` SSH alias (a server, CI), use HTTPS: `gh auth login && gh auth setup-git`, and set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`. Set `CLAUDE_CODE_PLUGIN_KEEP_MARKETPLACE_ON_FAILURE=1` to keep the last checkout when GitHub can't be reached.

## Update

Auto-update is off for this marketplace. To update: `claude plugin update sdd@claude-sdd`, then `/reload-plugins`. A project that must not move pins `ref` to a release tag (`sdd--v<version>`) on its marketplace source.

## Develop

See `CLAUDE.md`.
