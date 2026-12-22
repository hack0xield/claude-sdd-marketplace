# architecture

Architecture rules Claude picks up on its own when a task matches. No commands, hooks or settings.

| Skill | Applies when |
|---|---|
| `onion` | A project that follows Onion, hexagonal or clean architecture: adding, moving or wiring code, choosing where it belongs, adding an external dependency, testing core logic, reviewing structure |

`onion` reads the project's `CLAUDE.md` first: where each layer lives, which tool enforces the layer order, where the glossary is, and which parts of the repo follow the rules. Write those there; what the project says wins over the skill.

## Install

From your project's root:

```
claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
claude plugin install architecture@claude-sdd --scope project
```

Commit the `.claude/settings.json` these write. Changes: [CHANGELOG.md](CHANGELOG.md).
