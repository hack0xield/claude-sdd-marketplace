# claude-sdd

A Claude Code plugin marketplace. Its main plugin, **`sdd`**, is a spec-driven development flow for Claude Code: you approve a spec, then a plan, and Claude builds the feature, runs your checks and has two fresh agents review the result before you merge. [Three smaller plugins](#more-plugins) hold engineering rules Claude applies on its own.

```
claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
claude plugin install sdd@claude-sdd --scope project
```

Then run `/sdd:init` in a new Claude Code session. [Getting started](docs/getting-started.md) walks through a first feature.

## Why

Asking an agent to "build feature X" works until the feature is big enough that the agent has to guess. It fills gaps in the request, grades its own work, and the reasons behind its choices are lost when the session ends. `sdd` turns each feature into files on disk and puts a gate you control between the steps:

- **The spec says what and why.** An interview fills the gaps before any code exists. Acceptance criteria are written in EARS (Easy Approach to Requirements Syntax), so each one has a trigger and a result a test can check.
- **The plan says how,** step by step, with a check for each step. It cites the spec instead of restating it, and it is deleted when the feature is done.
- **Code is written in chunks** by fresh subagents, so the main session's context stays small.
- **Review is split:** one agent checks the change against the spec, another checks the code. Neither of them wrote it.
- **Scripts enforce the rules:** `sdd-check-spec` checks the form of specs and plans, `sdd-verify-plan` runs the checks, and a hook asks before any git write.

## How a feature goes

```mermaid
flowchart LR
  A["/sdd:spec-creator<br/>interview → spec.md"] -->|you: commit| B{{"you: plan it"}}
  B --> C["/sdd:implementation-planner<br/>plan.md"]
  C --> D{{"you: implement"}}
  D --> E["/sdd:implement, new session<br/>chunks of implementer agents"]
  E --> F["sdd-verify-plan<br/>your project's checks"]
  F --> G["reviewer + code-reviewer<br/>side by side, up to 4 rounds"]
  G -->|blocking findings| E
  G --> H["spec done, plan deleted"]
  H --> I{{"you: commit and merge"}}
```

Each gate is a word you say: "plan it" accepts the spec, and "implement" accepts the plan. Progress lives in the spec folder, so a new session can pick up where the last one stopped. Who does each step: [flow.md](plugins/sdd/docs/flow.md).

A criterion in a spec looks like this:

> **AC-3** WHEN the export is asked for a date range with no data, the CLI shall exit with code 2 and print a message that names the range.

## What you get

| Kind | Name | Does |
|---|---|---|
| Skill | `/sdd:init` | Sets up a repo once: detects projects and their stacks, writes `.claude/sdd.json` and the repo's sdd files |
| Skill | `/sdd:spec-creator` | Interviews you and writes `spec.md` |
| Skill | `/sdd:implementation-planner` | Reviews the spec and writes `plan.md` |
| Skill | `/sdd:implement` | Builds the plan, runs the checks and reviews, closes the spec |
| Skill | `/sdd:engineering-insights` | Keeps short `INSIGHTS.md` notes on what a future session would otherwise rediscover |
| Skill | `/sdd:session-review` | Reports the time, tokens and cost of an implement run |
| Agent | `sdd:implementer` | Writes the code and tests for a chunk of plan steps |
| Agent | `sdd:reviewer` | Read-only: checks the change against the spec |
| Agent | `sdd:code-reviewer` | Read-only: checks the code for bugs and broken callers |
| Agent | `sdd:spec-editor` | Applies a spec change you approved mid-flow |
| Command | `/sdd:commit-main` | Commits the branch and merges it into `main`, only when you run it |
| Hook | `sdd-git-guard` | Asks you before any git write by Claude |
| CLI | `sdd-check-spec`, `sdd-verify-plan`, `sdd-lint`, `sdd-test`, … | Scripts the skills call, on Claude's Bash PATH |

It works with any stack. Built-in adapters cover Python with uv, ruff and pytest (`python-uv`) and Node with Biome and Vitest (`node-biome-vitest`). The `generic` adapter takes your own lint and test commands, or you can write an adapter for your repo. A repo can hold several projects with different stacks.

## More plugins

Skills only: no commands to learn. Claude loads a skill when a task matches its description, and each skill reads your project's `CLAUDE.md` first, so what your project decides wins. They work with or without `sdd`.

| Plugin | Skill | Claude applies it when |
|---|---|---|
| [`architecture`](plugins/architecture/README.md) | `onion` | Adding, moving, wiring or testing code in a project that follows Onion, hexagonal or clean architecture |
| [`ops`](plugins/ops/README.md) | `docker-compose` | Deploying to your own hosts with Docker Compose over SSH, without a registry; a failed deploy or a service down |
| [`react`](plugins/react/README.md) | `performance` | Making React or Next.js code fast: Vercel Engineering's 70 rules (MIT), fitted to Next.js or client-only apps |

Install any of them the same way as `sdd`, with its own name:

```
claude plugin install architecture@claude-sdd --scope project
```

Each plugin has its own version and changelog. Install only the ones that fit the repo: every installed skill's description is loaded in each session.

## Requirements

- Claude Code with plugin support.
- `python3` 3.10 or newer on PATH. The scripts use only the standard library, whatever your project's stack.
- A git repository.

The skill-only plugins need only Claude Code.

## Install

1. From your project's root, add the marketplace and install the plugin at project scope (the two commands at the top). The repo is public, so no GitHub credentials are needed.
2. Commit the `.claude/settings.json` these write (`extraKnownMarketplaces` and `enabledPlugins`).
3. Every other clone runs the `install` line once: a plugin enabled only in project settings is not fetched.
4. In a new Claude Code session, run `/sdd:init`.

To install for every repo on your machine, drop `--scope project` from both lines.

Set `CLAUDE_CODE_PLUGIN_KEEP_MARKETPLACE_ON_FAILURE=1` to keep the last checkout when GitHub can't be reached.

## Update and pin

Auto-update is off for this marketplace. To update, run `claude plugin update sdd@claude-sdd` (or another plugin's name), then `/reload-plugins`. Each plugin is released on its own and tagged `<plugin>--v<version>`. To stay on one release, pin `ref` to its tag on the marketplace source in `.claude/settings.json`; a pin holds every plugin from this marketplace at that commit. What changed in each release: each plugin's `CHANGELOG.md` ([sdd's](plugins/sdd/CHANGELOG.md)).

**Status:** `0.x`, used daily in one repo. Until 1.0, a minor version may break `sdd.json` or the doc layout; the changelog says how to migrate.

## Docs

- [Getting started](docs/getting-started.md): install, set up, first feature.
- [flow.md](plugins/sdd/docs/flow.md): the steps, who does each and what each writes.
- [conventions.md](plugins/sdd/docs/conventions.md): the rules for specs, plans, IDs, review and the harness. Skills cite it as `conventions <n.n>`.
- [RATIONALE.md](plugins/sdd/docs/RATIONALE.md): why the flow looks like this, with the numbers that settled each choice.
- [sdd README](plugins/sdd/README.md): the plugin's components and requirements at a glance.

## This repo

```
.claude-plugin/marketplace.json   the catalog: one entry per plugin
plugins/<name>/                   one plugin; only its folder is copied on install
plugins/sdd/                      the flow
  skills/ agents/ commands/ hooks/
  bin/ lib/sdd/                   CLI launchers and their Python code, with stack adapters
  docs/ templates/ tests/
plugins/architecture/ ops/ react/ skills only: skills/<skill>/SKILL.md
docs/ site/ scripts/              docs, the catalog site and the release script; not shipped
```

Contributing, testing and releasing: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE).
