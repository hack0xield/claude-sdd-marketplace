# Changelog

## 0.1.0 (unreleased)

- Marketplace and plugin manifests; MIT license; install over HTTPS from the public repo.
- Scripts in `lib/sdd/`, run as `bin/` commands: `sdd-check-spec`, `sdd-verify-plan`, `sdd-ac-citations`, `sdd-session-metrics`, `sdd-lint`, `sdd-test`, and the `sdd-git-guard` PreToolUse hook (`hooks/hooks.json`).
- `.claude/sdd.json` per consuming repo: doc layout and ID prefixes, owner term, time zone, projects with their adapters and check commands, git guard settings.
- Adapters: `python-uv`, `node-biome-vitest` (fails a `-t` run that matched no test title), `generic`, or a project's own `file:` adapter.
- Spec and plan templates in `templates/`, used when a repo has no `<specs>/_template/`.
- Docs: `conventions.md` (doc, spec, plan and review rules, with project slots a repo's overlay fills), `flow.md`, `RATIONALE.md`.
- `/sdd:init` and `sdd-init`: detect projects and adapters, write `sdd.json`, the overlay, `INSIGHTS.md`, the skills index and a `check.sh` per project from the adapters' stages (`templates/`), never overwriting a file; print the `CLAUDE.md` and `permissions.deny` snippets.
- Skills `spec-creator`, `implementation-planner`, `implement`, `engineering-insights`, `session-review`; agents `implementer`, `reviewer`, `code-reviewer`, `spec-editor`; command `/sdd:commit-main`.
