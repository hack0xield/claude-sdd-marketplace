# react

React rules Claude picks up on its own when a task matches. No commands, hooks or settings.

| Skill | Applies when |
|---|---|
| `performance` | A React task about speed (slow first load, large bundle, live-updating views, long lists, janky input), or writing and reviewing React or Next.js code for performance |

`performance` is Vercel Engineering's React best-practices rules (MIT, see `skills/performance/LICENSE`), with a section that fits them to the app: Next.js, client-only (Vite) or React Native.

## Install

From your project's root:

```
claude plugin marketplace add https://github.com/hack0xield/claude-sdd-marketplace.git --scope project
claude plugin install react@claude-sdd --scope project
```

Commit the `.claude/settings.json` these write. Changes: [CHANGELOG.md](CHANGELOG.md).
