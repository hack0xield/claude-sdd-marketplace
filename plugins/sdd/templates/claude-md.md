## Spec-driven flow (sdd plugin)
- A feature goes spec → plan → code: `/sdd:spec-creator` writes the spec; when the {{OWNER}} says "plan it", `/sdd:implementation-planner` writes the plan; "implement" starts `/sdd:implement` in a new session. Who does what: the plugin's `docs/flow.md`.
- The {{OWNER}} is the sdd **owner**: they approve specs, plans and spec changes.
- Docs follow the plugin's `docs/conventions.md`, then this repo's overlay `{{OVERLAY}}`. Settings: `.claude/sdd.json`.
- **Never commit, merge or push until the {{OWNER}} asks in the current message.** The sdd git guard asks before every git write.
- Project skills and when each applies: `.claude/skills/README.md`.
- Before working in a folder, read the nearest `INSIGHTS.md` above it (`engineering-insights` skill, Read); record confirmed, non-obvious findings with that skill.
- Checks: {{CHECKS}}.
