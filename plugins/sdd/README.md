# sdd: Spec-Driven Development for Claude Code

A harness for building software from specs with Claude Code. The owner approves each step; Claude writes the spec, the plan, the code and the review.

- `spec-creator` interviews the owner and writes `spec.md` with acceptance criteria in EARS.
- `implementation-planner` reviews the spec and writes a temporary `plan.md`.
- `implement` runs the plan with `implementer` subagents, then `reviewer` and `code-reviewer` rounds, and deletes the plan when the spec is done.
- `sdd-check-spec` and `sdd-verify-plan` check specs, plans and the project's checks; stack adapters pick the lint and test commands per project.

Components:

- Skills: `/sdd:init` (once per repo), `/sdd:spec-creator`, `/sdd:implementation-planner`, `/sdd:implement`, `/sdd:engineering-insights`, `/sdd:session-review`.
- Agents: `sdd:implementer`, `sdd:reviewer`, `sdd:code-reviewer`, `sdd:spec-editor`.
- Command: `/sdd:commit-main` (the owner only).
- Hook: `sdd-git-guard` asks before any git write.
- Commands on PATH: `sdd-check-spec`, `sdd-verify-plan`, `sdd-lint`, `sdd-test`, `sdd-ac-citations`, `sdd-session-metrics`, `sdd-init`.
- Docs: [conventions](docs/conventions.md) (the rules), [flow](docs/flow.md) (who does what), [rationale](docs/RATIONALE.md) (why).

Each repo keeps `.claude/sdd.json` (conventions 9.1) and an overlay page with its project specifics (conventions 1.3). `/sdd:init` writes both, the root `INSIGHTS.md`, the skills index and a check script per project, and gives the `CLAUDE.md` section and `permissions.deny` rules to add, since a plugin can't ship them. Releases and changes: [CHANGELOG.md](CHANGELOG.md).

## Requirements

- Claude Code with plugin support.
- `python3` 3.10 or newer on PATH; the scripts use the standard library only, whatever the project's stack.
- A git repository.

## Install

See the marketplace README at the repository root.
