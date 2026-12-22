# sdd: Spec-Driven Development for Claude Code

A harness for building software from specs with Claude Code. The owner approves each step; Claude writes the spec, the plan, the code and the review.

- `spec-creator` interviews the owner and writes `spec.md` with acceptance criteria in EARS.
- `implementation-planner` reviews the spec and writes a temporary `plan.md`.
- `implement` runs the plan with `implementer` subagents, then `reviewer` and `code-reviewer` rounds, and deletes the plan when the spec is done.
- `sdd-check-spec` and `sdd-verify-plan` check specs, plans and the project's checks; stack adapters pick the lint and test commands per project.

Status: under construction. Components land in 0.1.0.

## Requirements

- Claude Code with plugin support.
- `python3` 3.10 or newer on PATH; the scripts use the standard library only, whatever the project's stack.
- A git repository.

## Install

See the marketplace README at the repository root.
