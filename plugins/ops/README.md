# ops

Deploy and run rules Claude picks up on its own when a task matches. No commands, hooks or settings.

| Skill | Applies when |
|---|---|
| `docker-compose` | Deploying to your own hosts with Docker Compose over SSH contexts, without a registry: compose files, Dockerfiles, deploy and ops scripts, server bootstrap, a failed deploy, a service down on a target |

The skill proposes one model (one compose file, target files, git-SHA image tags, `--wait` health gates) and ships copy-ready shapes in `skills/docker-compose/TEMPLATES.md`. Name your targets, services and single-instance services in the project's `CLAUDE.md`; the project's decisions win over the skill's proposals (marked **[P]**).

## Install

From your project's root:

```
claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
claude plugin install ops@claude-sdd --scope project
```

Commit the `.claude/settings.json` these write. Changes: [CHANGELOG.md](CHANGELOG.md).
