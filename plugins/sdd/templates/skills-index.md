# Project skills

The skills this repo uses beside the sdd plugin's flow skills. These tables are the one place that says when a skill applies: `spec-creator`, `implementation-planner`, plan steps, `reviewer` and `code-reviewer` use them (sdd `docs/flow.md`).

Claude Code finds skills only one folder deep (`.claude/skills/<name>/SKILL.md`), so the groups live here, not in subfolders.

## Project rules

Rules the model can't know from anywhere else: how this repo builds a kind of code. A plan step names every one that matches its work.

| Skill | What it does | Load when |
|---|---|---|

## References

Generic guides to tools and practices the model mostly knows. A plan step names one only when the step's main work is that skill's subject; running the tool, or writing ordinary code and tests with it, doesn't count. Why: a loaded skill stays in the session's context until the session ends (sdd RATIONALE R-16).

| Skill | What it does | Load when |
|---|---|---|

## Third-party sources

Vendored copies, reviewed before adding. To update, re-download from the source and review the diff.

| Skill | Source | Commit |
|---|---|---|
