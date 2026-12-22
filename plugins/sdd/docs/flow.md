# SDD flow

Skills do the work, two agents judge it. The skill and agent files are the source of truth; this page shows only the flow. Doc rules: [conventions.md](conventions.md) (cited as `conventions <n.n>`). Reasons: [RATIONALE.md](RATIONALE.md).

## Flow per feature spec

| # | Step | Done by | Ends with |
|---|---|---|---|
| 1 | Spec | skill `sdd:spec-creator`, session A | an interview with the owner, a `draft` `spec.md` in EARS with input provenance, listed in the status roadmap |
| 2 | Spec check | `sdd-check-spec <spec folder>` (run by `spec-creator`) | every requirement in scope is mapped; criteria in EARS; inputs tagged |
| — | Spec commit | owner says commit; the main session commits the spec on `docs/<folder>-spec` (`spec-creator` step 10) | the spec is committed; `implementation-planner` refuses an uncommitted one |
| — | Gate 0 | owner says plan it | the spec and its **[P]** items are accepted |
| 3 | Plan | skill `sdd:implementation-planner`, session A or another | a requirements review and the owner's answers, the workflow (`single-agent`, or `multi-agent` when the owner accepts parallel steps), the `Chunks:` line, `plan.md`, an `approved` spec; `sdd-check-spec` passes |
| — | Gate 1 | owner says implement | the plan and its **[P]** items are accepted |
| 4 | Implement | skill `sdd:implement`, new session B; each chunk of steps in a fresh `sdd:implementer` agent on Sonnet, or on Opus for chunks the plan marks `opus`, every fix round and an escalation on fixed triggers (conventions 8.11). Each reads only the spec items its steps cite (8.12), rules where they leave a choice instead of asking (7.13), and adds the 5.4 note to a `done` spec item it makes untrue | every plan step `[x]`; rulings and notes reported |
| 5 | Checks | `sdd-verify-plan <spec folder>` (run by `implement`): the project's full check, then the plan's other commands, once each; a command the full check already covers is only proved to select tests (conventions 9.3); a passing run is stored and reused while the tree and the commands stay the same | all pass |
| 6 | Review | agents `sdd:reviewer` (spec alignment, runs `sdd-verify-plan`) and `sdd:code-reviewer` (code), started side by side in fresh contexts by `implement`; from round 2 both get the `sdd-verify-plan --changed` list (conventions 8.6) | nothing blocks; at most 4 rounds |
| 7 | `architecture.md` changes, result docs, `INSIGHTS.md`, plan deleted, spec `done` | `implement`, session B or a new one | the report |
| — | Gate 2 | owner commits and merges (`/sdd:commit-main`) | rejected findings (`[-]`) seen |
| 8 | Stage end (below) | owner and main session, after a stage's last spec | stage `done` |

- A code problem goes back to step 4. A spec problem (what review marks kind `spec`, conventions 7.13; another mechanism or a ruling with every cited criterion met is a deviation, not one), or a fourth round that still blocks, goes to the owner as numbered change items with **[P]** wording; the owner's reply approves the change and its commit. The same session starts `sdd:spec-editor` in the foreground, which changes the spec by `spec-creator` without an interview, updates the plan (an `[x]` step the change makes wrong becomes an `R0` open finding), commits the spec and reports; the session tells the owner the commit and any new **[P]**, then step 4 continues. A change found while planning takes the same path, and the planner keeps the plan.
- Progress is on disk: step markers and Open findings in `plan.md`, changes in the working tree. A new session can continue after any step.
- **Stage end**: `sdd-check-spec --stage <id>` lists nothing, or the owner has accepted what it lists. The owner deploys; the main session checks the stage's "Done when" where the overlay says (conventions 4.1), cleans up `INSIGHTS.md` with `engineering-insights`, and sets the stage to `done` in the status roadmap.
- **Reopen**: when a `done` spec turns out broken, the main session sets it back to `in progress`, writes a new `plan.md` with the problem in its Open findings (conventions 8.8), sets the stage back to `in progress` if it was `done`, and the flow goes to step 4. The 4-round count starts again.
- **Measure**: after a run, `sdd:session-review` in a fresh session reports its time, tokens and cost per agent and proposes tooling changes.

## Who writes what

| Part | Type | Writes |
|---|---|---|
| `spec-creator` | skill | `spec.md`, the spec's entry in the status roadmap |
| `implementation-planner` | skill | `plan.md`, the spec's `Status:` (`approved`); never the spec's content |
| `implement` | skill | code, tests, the spec's status, 5.4 notes in `done` specs, the plan's markers and Open findings, the stage's status, `architecture.md` changes the spec decided, result docs, `INSIGHTS.md`; deletes the plan. Its `implementer` agents write only their steps' files and 5.4 notes (conventions 8.11) |
| `engineering-insights` | skill | `INSIGHTS.md` entries; promotions only after the owner approves |
| `session-review` | skill, fresh session after a run | a report in `<tooling folder>/review-<spec>/` and a row in the repo's `baselines.md`; proposals only |
| `init` | skill, once per repo | `.claude/sdd.json`, the overlay, root `INSIGHTS.md`, the skills index, a check script per project when none exists |
| `implementer` | agent, `sonnet` (`opus` for marked chunks, fix rounds and escalations, by `implement`) | its steps' `Files` and mechanical fallout, for a chunk, a fix round or a wave step |
| `spec-editor` | agent, `opus`, started by `implementation-planner` or `implement` | an owner-approved change to `spec.md` and the requirement docs `spec-creator` may write, `plan.md` for `implement`; commits the spec |
| `reviewer` | agent, `sonnet` | nothing; returns findings on spec alignment |
| `code-reviewer` | agent, `opus` | nothing; returns findings on the code |
| `sdd-check-spec`, `sdd-verify-plan`, the project's check | scripts | nothing tracked; `sdd-verify-plan` keeps its last passing run in the git dir |
| `/sdd:commit-main` | command, the owner only | the branch's commits and one merge into `main`; never pushes |

## Rules for agents

- An agent's limits come from its `tools` list and its prompt. Repo-wide limits are `permissions.deny` in the repo's `.claude/settings.json` (a plugin can't ship them); the plugin's `PreToolUse` hook (`sdd-git-guard`) asks for approval before any git write, except `spec-editor`'s spec commit (conventions 9.5).
- Agents judge; they don't write and don't spawn agents. Exception started by `implementation-planner` or `implement`: one `spec-editor` per owner-approved spec change, writing the spec (and for `implement` the plan) and committing the spec, the one git write the hook lets an agent make. Exceptions started by `implement`: one `implementer` agent per chunk of steps and per review fix round, writing only its steps' files and their mechanical fallout (conventions 8.11); and under a `multi-agent` plan, for each wave of parallel steps, one built-in `general-purpose` test-writer for the wave and one `implementer` per step, each writing only its own files (5.4 notes it lists, and the session adds them), in parallel only when the plan's `After:` lines allow it (conventions 8.9, 8.10). Wide reading and web research go to the built-in agents.
- Prompts don't restate `CLAUDE.md`, specs or skills. Subagents load `CLAUDE.md` themselves; the repo's skills are listed in its skills index (`.claude/skills/README.md`).
- To add an agent or a skill for the flow, first show that an existing one can't do the job.

## Skills index

Each repo keeps `.claude/skills/README.md` (`templates/skills-index.md`): one row per skill, split into **project rules** (how this repo builds a kind of code; the planner names every one that matches a step) and **references** (a tool's or library's guide; named only for a step whose main work is that tool). A step's `Skills:` line names them, and a worker loads only those.
