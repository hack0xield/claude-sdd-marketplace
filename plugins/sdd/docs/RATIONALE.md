# Why the flow looks like this

The reasons behind [flow.md](flow.md) and [conventions.md](conventions.md), with the evidence that settled each one. The numbers come from the first repo that ran this flow (a Python service with a web UI, 2026-11 to 2026-12). Don't propose again an option turned down here unless a run gives new evidence.

## Roles

- **R-1** One writer at a time after gate 1; agents only judge. Handovers between writing agents lost the reasons behind decisions, and a subagent can't ask the owner (2026-12-01).
- **R-2** A skill per stage, each in its own session, with the spec folder carrying the work between them. The planning conversation stays out of the implementing session.
- **R-3** Spec and plan are two skills with a gate between them: the owner settles what before how is written, and saying "plan it" is the approval, as "implement" is for the plan. The spec comes out of an interview in six categories, because each question the agent must ask is a hole an implementer would fill with a guess (2026-12-03).
- **R-4** `tools` lists and `permissions.deny` instead of a regex guard hook: the first cycle with 7 agents and a guard needed 14 subagent runs for two items, and each guard fix opened a new bypass (2026-11-28). The one hook left is the git-write guard.
- **R-5** To add an agent or skill, first show an existing one can't do the job: every added part is read by every session that loads it.

## Specs

- **R-6** Only an open point about what the user or a contract sees is a question for the owner; how to build it is the planner's or the implementer's, and criteria pin observable results (conventions 7.12, 7.13). Over 24 specs, 54 commits changed spec text after approval (about 2.25 per spec), and 7 of 12 sampled fixes only followed a mechanism or an internal detail, while each went to the owner and a new spec session (2026-12-12).
- **R-7** EARS criteria and provenance tags are checked by `sdd-check-spec`, not left to the skill text: skill instructions can be ignored, a failing check can't (2026-12-03).
- **R-8** Spec anchoring (owner, 2026-12-13): plans cite needs and each worker reads only what its task cites, implementers rule instead of asking, the spec and the code are reviewed apart by `reviewer` (Sonnet) and `code-reviewer` (Opus) side by side, and `done` specs get a note when code changes what they pin (conventions 5.4, 7.13, 8.6, 8.12). Builders read what their task cites (Kiro, Superpowers); a plan step is unambiguous, not complete, and workers make rulings, not stalls (Superpowers); spec compliance and code quality are reviewed apart with a hard verdict per criterion (Superpowers; Anthropic, harness design 2026); specs stay spec-anchored, not only spec-first (Böckeler, martinfowler.com 2025).
- **R-9** The 5.4 note is written by whoever changes the code: nothing else made it happen, and nothing stopped a worker from editing a criterion to make its code pass (owner, 2026-12-13).
- **R-10** A spec change approved during planning or implementing runs in a `spec-editor` subagent started by that session, not in a second session: each change took about 5 manual steps (ask for a prompt, open a session, paste, accept, say commit, go back), and specs change about 2.25 times after approval. The agent's fresh context keeps the rule that the implementer doesn't grade against criteria it wrote; the owner approves the content, and `reviewer` judges the code against the committed spec. Its commit passes the git guard by `agent_type`, only for `git add`/`git commit` of docs paths (2026-12-15).

## Plans and workers

- **R-11** Single-agent is the default and the planner picks it without asking; it asks only when the spec has parts worth building at the same time. Separate tests alone were not worth the question or the handovers (owner, 2026-12-04). Parallel steps pay off when a spec has parts that meet only at an interface, such as a web UI and an API (2026-12-03). One writer per file set: steps run in parallel only after an interface step, with no shared file (checked by `sdd-check-spec`).
- **R-12** `implement` runs steps in chunks, each in a fresh subagent, and the planner picks the chunks: one session doing all 8 steps of a spec ran about 470 tool calls, reached about 368k tokens and was compacted twice, and every call resent the whole context (2026-12-09). A subagent per step would add a cold start and reread the same files, so a chunk is consecutive steps on the same modules. Goal: the main session stays at about 50–100k tokens per spec.
- **R-13** Chunk size: a chunk costs about 1 M tokens just to exist (cold start, plus the main session's turns to start and verify it), and a small step merged into a neighbour adds about 0.7 M. Cost grows with turns × context: one chunk of two large steps (22 files) ran 86 turns at about 196k context each, 28 % of the session's cost (2026-12-09).
- **R-14** Chunks run on Sonnet; Opus only for a marked chunk, fix rounds and escalations: six Opus chunk agents cost $17 of a $23 run, and Sonnet costs about half (2026-12-09); a Sonnet fix round with a speed target ran out of turns (owner, 2026-12-11). A weaker model shows as more turns rather than failures, so hitting `maxTurns` is the main escalation trigger.
- **R-15** Order by risk: invariant, property and golden tests go right after the core they test. When they came last, they found a spec conflict only after the rest was built; the redo took 18 min and about 6 M tokens (2026-12-09).
- **R-16** Skills are split into project rules and references, and a step names a reference only for its own subject: a plan that named every skill whose trigger matched kept four generic guides loaded for the whole session (2026-12-04).

## Checks

- **R-17** One `sdd-verify-plan` run replaces running each step `Check` and Verification line by hand, and skips commands that only rerun tests the full check already ran: each check ran up to five times per step, and every run is a turn that re-sends the context (2026-12-04). Verification commands that only rerun those tests are skipped too: one run took about 7 min, 220 s of it 21 Verification commands rerunning files the full check had passed, and the script runs 2–5 times per feature (2026-12-09).
- **R-18** A step `Check` never runs the project's check: about 28 full-suite runs took 65 of a session's 142 min (2026-12-09).
- **R-19** Every `Check` runs from the project's folder: `sdd-verify-plan` runs commands there, so all 26 commands of one plan that began with `cd <project> &&` failed (2026-12-15).
- **R-20** `sdd-verify-plan` runs once before review round 1 and then only inside `reviewer`, once per round: the main session and the reviewer ran it on the same tree in rounds 2–4, about 28 min of repeats (owner, 2026-12-11).
- **R-21** `sdd-verify-plan` reuses its last passing run when nothing it checks changed, and the reviewer starts it in the background and reads its output last: round 1 ran it twice on the same tree, and each round took about the run's time, 7.7–9.5 min against runs of 7.1–7.3 min, though reading didn't depend on it (2026-12-12).
- **R-22** After the last review round, `implement` reruns only the project's check and the changed test files when only tests changed: the full rerun cost about 7 min for test-only fixes (2026-12-12).
- **R-23** The project's check stops at the first failure, so each step lints its own files before its `Check`: a lint error found later costs a fix round and a rerun.

## Review

- **R-24** One read-only `reviewer` in a fresh context opens the source requirements itself, so a requirement the spec leaves out is still caught. Its Bash means read-only is not fully enforced; accepted. *Replaced by R-27, 2026-12-22: the reviewer judges against the spec alone; the Bash note stands.*
- **R-25** Two reviewers side by side, spec and code apart: one reviewer covering both was too much for one step, and side by side the round costs the slower one's time, not the sum. From round 2 both get the script's changed-files list, which can't miss a file the session forgot (owner, 2026-12-13).
- **R-26** The round limit (4) and the fresh session stay rules in text until a script runs the flow.

## Sources

- **R-27** The flow checks against the spec alone and names no requirement doc, roadmap or architecture doc (owner, 2026-12-22). The first repo traced each spec to numbered requirement docs through roadmap stage items, and `sdd-check-spec` checked the mapping, the cited IDs, coverage and stage completion. A second repo had none of those docs, or kept them in other shapes: issues, a brief, one README. Keeping the tracing meant `sdd.json` keys and a doc layout every repo had to copy. So a spec names its sources in free text, `spec-creator` finds them by what `CLAUDE.md` points to, each component finds the invariants the same way, `reviewer` judges the code against the spec, and whether the spec covers its sources is the owner's call when they say *plan it*. A repo that wants tracing keeps it in its own docs and `CLAUDE.md`.
