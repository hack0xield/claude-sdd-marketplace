# Changelog

## 0.2.1 (2026-12-25)

- Fix: the git guard now lets `spec-editor`'s spec commit through when it starts with one `cd <dir> &&`. Before this fix, an agent whose shell started in a subfolder ran `cd <root> && git commit …`, and the owner was asked to approve it.

## 0.2.0 (2026-12-22)

Breaking: the flow no longer depends on a requirement doc, a roadmap or an architecture doc. The spec is the only standard it checks against (RATIONALE R-27).

- `sdd-check-spec` checks a spec's form and state only: no `Stage:` line check, no requirement mapping, no cited-ID check; `--coverage` and `--stage` are gone.
- `sdd.json`: `docs.numbered`, `docs.requirements`, `docs.roadmaps`, `docs.stage_letters` and `docs.stageless` are dropped; a file that still has them loads with a one-line warning. `docs.overlay` defaults to `.claude/sdd-overlay.md`.
- The overlay holds only the four project slots (conventions 1.3): contract, input cost, the interview column, EARS examples. No layout table.
- Spec template: `Sources:` replaces `Stage:`; `(covers …)` is optional free text. Spec folders are `<specs>/<project>/<slug>/`.
- Skills and agents find requirement sources, invariants and boundaries through the root and project `CLAUDE.md`; `implement` keeps no stage status and decides which doc a structural decision changes; `reviewer` judges against the spec, without a requirements table.
- `/sdd:init` asks no doc-layout questions and reports no missing docs.

## 0.1.0 (2026-12-22)

- Marketplace and plugin manifests; MIT license; install over HTTPS from the public repo.
- Scripts in `lib/sdd/`, run as `bin/` commands: `sdd-check-spec`, `sdd-verify-plan`, `sdd-ac-citations`, `sdd-session-metrics`, `sdd-lint`, `sdd-test`, and the `sdd-git-guard` PreToolUse hook (`hooks/hooks.json`).
- `.claude/sdd.json` per consuming repo: doc layout and ID prefixes, owner term, time zone, projects with their adapters and check commands, git guard settings.
- Adapters: `python-uv`, `node-biome-vitest` (fails a `-t` run that matched no test title), `generic`, or a project's own `file:` adapter.
- Spec and plan templates in `templates/`, used when a repo has no `<specs>/_template/`.
- Docs: `conventions.md` (doc, spec, plan and review rules, with project slots a repo's overlay fills), `flow.md`, `RATIONALE.md`.
- `/sdd:init` and `sdd-init`: detect projects and adapters, write `sdd.json`, the overlay, `INSIGHTS.md`, the skills index and a `check.sh` per project from the adapters' stages (`templates/`), never overwriting a file; print the `CLAUDE.md` and `permissions.deny` snippets.
- Skills `spec-creator`, `implementation-planner`, `implement`, `engineering-insights`, `session-review`; agents `implementer`, `reviewer`, `code-reviewer`, `spec-editor`; command `/sdd:commit-main`.
