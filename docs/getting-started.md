# Getting started with sdd

From an empty setup to a first merged feature. Commands in `code` run in your shell; `/sdd:…` lines and quoted words are typed in Claude Code.

## 1. Install

From your project's root:

```
claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
claude plugin install sdd@claude-sdd --scope project
```

Commit `.claude/settings.json`. Teammates run the `install` line once in their clone.

Check that `python3 --version` prints 3.10 or newer: every `sdd-*` command is a Python script.

## 2. Set up the repo: `/sdd:init`

Start a new Claude Code session and run `/sdd:init`. It:

1. Detects your projects by their build files (`pyproject.toml`, `package.json`, …) and proposes an adapter for each.
2. Asks you, in one batch, what it can't detect: what to call you in its messages (`owner`), your time zone, your projects and their check commands, where specs go, and which files must never be committed. Each question comes with a proposal, and a question you skip takes it.
3. Writes these files and never overwrites one that exists:

   | File | What it is |
   |---|---|
   | `.claude/sdd.json` | Settings the scripts read: projects, adapters, checks, paths, git guard |
   | `.claude/sdd-overlay.md` | Your repo's additions to the rules: what counts as a contract, what costs most, examples in your domain |
   | `INSIGHTS.md` | Short notes on findings a later session would otherwise rediscover |
   | `.claude/skills/README.md` | Index of your repo's own skills, so the planner can name them per step |
   | `<project>/check.sh` | Only if the project has no check: lint and tests, one `ok <stage>` or `FAIL <stage>` line per stage |

4. Shows a `CLAUDE.md` section and `permissions.deny` rules to add, since a plugin can't ship them, and adds them if you say yes.
5. Runs each project's check once.

Commit the result.

**Your check script.** `sdd-verify-plan` reads only the stage lines, so a check you already have works if it prints them. `./check.sh` is the fast check and `./check.sh --full` the full one.

## 3. Write a spec: `/sdd:spec-creator <feature>`

Describe the feature in a sentence, or point at an issue or a doc. The skill reads your repo, then interviews you in one batch across six categories (data and loading, display and sorting, interactions, state and persistence, feedback, edge cases). Each question comes with its own proposal marked **[P]**, and a question you skip takes it.

It writes `docs/specs/<project>/<slug>/spec.md` with status `draft`:

- the problem, goals and non-goals;
- acceptance criteria `AC-n` in EARS, each with one trigger and one result a test can check;
- edge cases, non-functional requirements, and every input tagged with where it comes from and what it costs;
- decisions `D-n` with the options rejected, and any open questions.

`sdd-check-spec` checks the form before the skill stops. Read the spec, ask for changes, then say **"commit"**. The spec is committed on a `docs/<slug>-spec` branch.

## 4. Plan it: "plan it"

Saying **"plan it"** accepts the spec, including its **[P]** answers. `/sdd:implementation-planner` reviews the requirements and asks about anything unclear. It may suggest a simpler way to build part of the feature. Then it writes `plan.md` next to the spec:

- the feature branch (`feature/<slug>` by default);
- at most 8 steps, each with its files, the criteria it covers and a check command;
- a verification line for each criterion;
- chunks: which steps one fresh `sdd:implementer` agent builds together, and which need a stronger model.

The spec goes to `approved`. The plan is temporary: it is deleted when the feature is done.

## 5. Implement it: "implement", in a new session

Open a **new** session, so the code isn't written by the session that wrote the spec, and run `/sdd:implement docs/specs/<project>/<slug>`. Saying "implement" accepts the plan.

- It creates the plan's branch and sets the spec to `in progress`.
- It runs the steps in chunks, each in a fresh `sdd:implementer` agent that reads only the spec items its steps cite. Where the plan leaves a choice, an implementer decides and reports it as a *ruling*; it doesn't stop to ask.
- `sdd-verify-plan` runs your full check, then every step check and verification command once.
- `sdd:reviewer` (against the spec) and `sdd:code-reviewer` (the code) review the branch side by side. Blocking findings go back to an implementer, for up to 4 rounds.
- If the spec itself turns out wrong (two criteria conflict, or one can't be met), you get numbered change items to approve. `sdd:spec-editor` applies and commits the ones you approve, and the work continues.
- At the end it updates the result docs and `INSIGHTS.md`, sets the spec to `done`, deletes the plan and reports: each criterion with its evidence, the rulings, and any findings it rejected, with reasons.

If a session stops halfway, run `/sdd:implement` on the same folder again. The plan's step markers say where to continue.

## 6. Merge: `/sdd:commit-main`

Read the report and the diff. Then run `/sdd:commit-main`: it commits the branch's work, with the spec in its own commit, and merges the branch into `main` with `--no-ff`. It never pushes.

## What you'll see along the way

- **Git prompts.** `sdd-git-guard` asks you before every git write by Claude, except the commit of a spec change you approved. Approving a prompt approves that one command only.
- **[P] items.** A **[P]** marks Claude's proposal. Saying "plan it" or "implement" accepts the open ones, so read them before you say it.
- **INSIGHTS.md.** After a feature, a few lines may land in `INSIGHTS.md`: a trap in a library, a command that works, a dead end. Sessions read it before working in that folder.
- **Measuring a run.** `/sdd:session-review` in a fresh session reports where an implement run spent its time and tokens.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `/sdd:…` commands don't exist in a fresh clone | A plugin enabled only in project settings isn't fetched. Run `claude plugin install sdd@claude-sdd --scope project` once |
| `sdd-check-spec: command not found` in your own shell | The commands are on Claude's Bash PATH only. Ask Claude to run them, or call `plugins/sdd/bin/…` from the plugin's install folder |
| A script warns about old `sdd.json` keys | A newer release dropped them. Remove the keys the warning names; see the [CHANGELOG](../plugins/sdd/CHANGELOG.md) |
| `sdd-verify-plan` exits 2 | The plan's project has no check command. Add `check`/`check_full` to `.claude/sdd.json`, or a `check.sh` that prints stage lines |
| The marketplace can't be updated offline | Set `CLAUDE_CODE_PLUGIN_KEEP_MARKETPLACE_ON_FAILURE=1` to keep the last checkout |

## Next

- The full flow, step by step: [flow.md](../plugins/sdd/docs/flow.md).
- The rules the skills follow: [conventions.md](../plugins/sdd/docs/conventions.md).
- Why it works this way: [RATIONALE.md](../plugins/sdd/docs/RATIONALE.md).
