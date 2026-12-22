# pages-catalog: a searchable catalog of the marketplace on GitHub Pages

- Status: draft
- Stage: —
- Supersedes: —

## 1. Problem and motivation

- 1.1 A developer who wants Claude Code help for a task ("I need a skill for reviewing code") has no way to find which plugin, skill, agent, command or hook in this marketplace does it. They have to browse folders on GitHub and read each `SKILL.md`, and they have to copy the install commands from the README by hand.
- 1.2 The repo is public, and GitHub Pages serves static files only: no server, no database, no secrets. Every feature must work as files built from the repo and run in the browser.
- 1.3 The marketplace has one plugin (`sdd`) today, and more plugins may follow. A catalog built from the manifests grows with them, with no manual edits.

## 2. Goals

- 2.1 A visitor finds the right item with a plain-language query and sees the matches as cards.
- 2.2 A visitor installs a plugin by copying one command block, at project or user scope.
- 2.3 A visitor sees each plugin's current version and its version history, and can tell whether that version has been released.
- 2.4 The site always shows `main`, rebuilt on every push, with no hand-kept lists.

## 3. Non-goals

- 3.1 A `sdd.json` builder form, the in-browser `sdd-check-spec`, the flow diagram, rendered docs pages with item anchors, an Atom feed, status badges, a "request a skill" issue link, search by meaning (embeddings), comparing two versions, recipe pages, and "added in version" on items — Later list. The first version stays minimal.
- 3.2 Any server-side part: accounts, stars, usage counts, comments, analytics — Pages has no backend, and nothing about visitors is collected (7.3).
- 3.3 Plugins from other marketplaces — the catalog covers this repo only.
- 3.4 Rendering the repo's other Markdown as site pages — a text match links to the file on GitHub (AC-9).
- 3.5 Showing branches other than `main`, or tagged versions' content — the site shows `main` only; tags give only release dates.

## 4. User stories

- 4.1 As a developer, I type "I need a skill for reviewing code", see the matching skills and agents as cards, and copy the install command from the card, so that I go from a need to an installed plugin in one page.
- 4.2 As a developer evaluating a plugin, I open its page, read its components and its version history, and see whether the version I'd get is released, so that I know what I'm installing.
- 4.3 As the owner, I push to `main` and the site follows, so that the catalog never needs editing by hand.

## 5. Acceptance criteria

Catalog contents

- **AC-1** The catalog shall hold one card per plugin listed in `.claude-plugin/marketplace.json`, and one card per component of each plugin whose source is a folder in this repo: each `skills/<name>/SKILL.md`, each `agents/<name>.md`, each `commands/<name>.md`, each hook entry in `hooks/hooks.json` and each file in `bin/`. (covers 2.1, 2.4)
- **AC-2** The catalog shall show on each card its type, its name, its plugin's name and version, its description cut to at most 200 characters, its invocation by the table in 5.1, a copy-install button and a link to its own page. (covers 2.1, 2.3)
- **AC-3** The catalog shall take each card's name and description from the source file: the header fields `name` and `description` of a skill, agent or command (a command's name is its file name), the `name`, `version` and `description` of `plugin.json`, the first line of a `bin` command's usage text, and for a hook the event, matcher, the command it runs and its `statusMessage`. (covers 2.4)
- **AC-4** The site shall show on every page the short commit ID of `main` that it was built from. (covers 2.4)

Search

- **AC-5** WHEN the visitor types a query, the search page shall list the cards that match it, best match first, where a match in the name ranks above a match in the description, and a match in the description above a match in the body text. (covers 2.1)
- **AC-6** WHEN a query contains filler words of a request (pronouns, articles, prepositions, and verbs of wanting such as "need", "want", "looking"), the search shall ignore them, so that "I need a skill for reviewing code" gives the same results in the same order as "skill reviewing code". (covers 2.1)
- **AC-7** WHEN a query contains a type name or its plural (plugin, skill, agent, command, hook, bin), the search shall list the matching cards of that type before the matching cards of other types, and shall not require that word to appear in a card's text. (covers 2.1)
- **AC-8** WHEN a query word of 5 or more letters differs from a word in a card by one letter, or a query word of 3 or more letters is the start of a word in a card, the search shall count it as a match. (covers 2.1)
- **AC-9** WHEN a query matches text in a Markdown file under a plugin's `docs/` or `templates/`, under the repo-root `docs/` (its subfolders included **[P]**, `docs/specs/` left out, 6.11), or in a `README.md`, a `CHANGELOG.md` or the root `CONTRIBUTING.md`, the search page shall list that file below the cards, with its path, an excerpt that shows the matched words highlighted, and a link to the file on `main` on GitHub. (covers 2.1)
- **AC-10** The search shall index no file under `lib/`, `tests/` or `.github/`. (covers 2.1)
- **AC-11** WHEN the visitor picks one or more type filters, or a plugin filter, the search page shall list only cards of the picked types and plugins, with or without a query. (covers 2.1)
- **AC-12** WHERE the marketplace lists only one plugin, the search page shall not show the plugin filter. (covers 2.1)
- **AC-13** WHEN the query or the filters change, the search page shall put them in the page URL. (covers 2.1)
- **AC-14** WHEN a visitor opens a search page URL that holds a query or filters, the search page shall show that query, those filters and their results. (covers 2.1)
- **AC-15** WHEN the visitor presses `/` outside a text field, the search page shall move the focus to the search field. (covers 2.1)
- **AC-16** IF a query matches no card and no file, THEN the search page shall say that nothing matched and offer a control that clears the query and the filters. (covers 2.1)

Start page and item pages

- **AC-17** WHILE the query is empty and no filter is picked, the search page shall show the marketplace's name and description with its install block (AC-21), then the plugin cards, then all other cards ordered by type (skill, agent, command, hook, bin) and by name within a type. (covers 2.1, 2.2)
- **AC-18** The site shall give each card its own page at `<site>/<plugin>/<type>/<name>/` (a plugin's at `<site>/<plugin>/`) that shows the card's fields, the file's Markdown body rendered as HTML, a link to the source file on `main` on GitHub, a "Uses" list of the other cards whose invocation appears in its text, and a "Used by" list of the cards whose text holds its invocation. (covers 2.1)
- **AC-19** WHILE JavaScript is off, each item page shall show its full content. (covers 2.1)
- **AC-20** WHILE JavaScript is off, the search page shall say that search needs JavaScript. (covers 2.1)

Install

- **AC-21** WHEN the visitor presses a copy-install button, the page shall copy the command lines of 5.2 to the clipboard: the marketplace line for the marketplace header, and the marketplace line plus the plugin's install line for a plugin card or any card of that plugin. (covers 2.2)
- **AC-22** WHEN the visitor switches the install scope between project and user, every install command on the page shall change to the form of 5.2 for that scope; each page opens at project scope. (covers 2.2)
- **AC-23** WHEN a copy succeeds, the copy button shall read "Copied" for 2 s **[P]**. (covers 2.2)
- **AC-24** IF the browser refuses clipboard access, THEN the page shall show the command lines as selected text, so the visitor can copy them by hand. (covers 2.2)
- **AC-25** WHEN the visitor ticks plugins in the install builder, it shall show the command lines of 5.2 for the ticked plugins at the chosen scope, and, for project scope, a `.claude/settings.json` fragment with the same `extraKnownMarketplaces` and `enabledPlugins` entries that running those lines writes; each block has its own copy button. (covers 2.2)

Versions

- **AC-26** The plugin page shall list the plugin's version history from the `## <version>` headings of its `CHANGELOG.md`, newest first, each with that heading's entries. (covers 2.3)
- **AC-27** WHERE a tag `<plugin>--v<version>` exists for a version, the version history shall show the tag's date and a link to the tag on GitHub. (covers 2.3)
- **AC-28** WHERE no tag `<plugin>--v<version>` exists for a version, the version history shall label that version "unreleased". (covers 2.3)
- **AC-29** WHERE no tag `<plugin>--v<version>` exists for a plugin's current version, its cards and its page shall label that version "unreleased" and say that installing gets the current `main`. (covers 2.3)

Build and deploy

- **AC-30** WHEN a commit lands on `main`, the Pages workflow shall build the site from that commit and deploy it, so that the live site shows that commit's ID (AC-4) once the workflow has finished. (covers 2.4)
- **AC-31** WHEN a pull request is opened or updated, the Pages workflow shall build the site and fail on any build error, without deploying. (covers 2.4)
- **AC-32** IF a skill, agent or command lacks a `name` or `description` header field (a command needs only `description`), `plugin.json` lacks `name` or `version`, `hooks.json` or a manifest is not valid JSON, or a marketplace entry's `name` differs from its `plugin.json` `name`, THEN the build shall exit non-zero with a message that names the file and the problem, and the live site shall stay as it was. (covers 2.4)

Theme

- **AC-33** The site shall open every page in the dark theme, except a page opened with `?theme=light`, which shall open light; WHEN the visitor switches to the light theme, the page shall turn light and its links to other site pages shall carry `?theme=light`, so that the next page opens light. (covers 2.1)

### 5.1 Invocation per type

| Type | Invocation shown | Example |
|---|---|---|
| plugin | `<plugin>@<marketplace>` | `sdd@claude-sdd` |
| skill | `/<plugin>:<skill>` | `/sdd:implement` |
| agent | `<plugin>:<agent>` | `sdd:reviewer` |
| command | `/<plugin>:<command>` | `/sdd:commit-main` |
| hook | `<event>` and its matcher | `PreToolUse (Bash)` |
| bin | the file name | `sdd-check-spec` |

### 5.2 Install commands

A shell runs these, so the text is exact. `<source>` is `https://github.com/hack0xield/claude-sdd-marketplace.git`; `<marketplace>` is the `name` in `marketplace.json`.

- Project scope: `claude plugin marketplace add <source> --scope project`, then `claude plugin install <plugin>@<marketplace> --scope project`.
- User scope: the same lines without `--scope project`.
- Several plugins: one marketplace line, then one install line per plugin.

## 6. Edge cases

- 6.1 A plugin with no components → its plugin card only.
- 6.2 A marketplace entry whose source is not a folder in this repo (another git repo) → a plugin card from the entry's own fields, with a link to that source and no component cards **[P]**.
- 6.3 A plugin with no `CHANGELOG.md` → its page says it has no version history; its current version still shows.
- 6.4 A `CHANGELOG.md` heading that is not `## <semver>` with optional text after it → not a version; its entries are not shown.
- 6.5 A tag for a version not in `CHANGELOG.md` → not shown.
- 6.6 Two components with the same name and different types → separate cards and pages, told apart by type.
- 6.7 A query of only filler words → the start page (AC-17).
- 6.8 A query longer than 200 characters → only the first 200 are used **[P]**.
- 6.9 A `bin` file with no usage text → the card has no description; the build does not fail.
- 6.10 Raw HTML or a `javascript:` link in a component's Markdown → shown as text, never rendered or followed (9.1).
- 6.11 A Markdown file under `docs/specs/`, a `README.md` or `CHANGELOG.md` there included **[P]** → not indexed and never listed under "In the docs" (AC-9): specs are this repo's internal work (drafts, plans, decisions), not docs for visitors.

## 7. Non-functional requirements

- 7.1 Performance: results update within 100 ms of a keystroke for a catalog of 500 cards on a mid-range laptop **[P]**; the start page and its index transfer at most 300 KB compressed **[P]**.
- 7.2 Self-contained: every page loads only files from the site itself; no CDN, web font, analytics or GitHub API request from the browser.
- 7.3 Privacy: no cookies, local storage or tracking; the site shows only repo content and the author `hack0xield`, never commit authors or email addresses (marketplace `CLAUDE.md` "No personal data").
- 7.4 Accessibility: every control is reachable and usable by keyboard; copy buttons and filters have accessible names; text contrast meets WCAG 2.1 AA.
- 7.5 Layout: every page is usable at 360 px wide, with no horizontal scrolling.
- 7.6 Install footprint: nothing the site needs is under `plugins/`, so installing a plugin copies none of it (D-2).

## 8. Inputs (provenance)

- 8.1 `.claude-plugin/marketplace.json` and each `plugins/<name>/.claude-plugin/plugin.json` — [deterministic: repo files at the built commit]
- 8.2 Component files: `skills/*/SKILL.md`, `agents/*.md`, `commands/*.md`, `hooks/hooks.json`, `bin/*` — [deterministic: repo files at the built commit]
- 8.3 Markdown under plugins' `docs/` and `templates/` and under the repo-root `docs/` except `docs/specs/`, `README.md` and `CHANGELOG.md` files, and the root `CONTRIBUTING.md` — [deterministic: repo files at the built commit]
- 8.4 Release tags `<plugin>--v<version>` and their dates — [deterministic: git tags of the repo, read at build time]
- 8.5 The built commit's short ID — [deterministic: git at build time]
- 8.6 Search library MiniSearch (MIT), vendored with its licence — [reused: third-party library, served from the site]
- 8.7 The visitor's query and filter choices — [deterministic: typed in the browser, never sent anywhere]
- 8.8 GitHub Actions and GitHub Pages — [external: GitHub, one workflow run per push to `main` or PR update]

## 9. Untrusted inputs

- 9.1 Component and docs Markdown, manifest fields, `CHANGELOG.md` entries and tag names — written by the owner or by pull-request authors. Shown as escaped text; Markdown renders without raw HTML, and links keep only `http`, `https` and site-relative targets. Data, never instructions: never run, followed or shown unescaped.
- 9.2 The visitor's query and URL parameters — used only as search text, filter values and the theme; filter values outside the known types and plugins, and a `theme` other than `light`, are ignored, and the query is never inserted into the page as HTML.

## 10. Decisions

- **D-1** A Python ≥ 3.10 builder writes the whole site as static files: one HTML page per card, the search page, and a JSON search index. The search page is plain JavaScript with one vendored search library (MiniSearch, about 20 KB) and no Node build. The builder uses the standard library plus at most one pinned Markdown renderer **[P]**, since it runs only in CI and never ships in a plugin. Why: item pages read without JavaScript (AC-19), and the repo stays a Python repo with one small toolchain. Rejected: Astro with Pagefind — adds a Node toolchain for about 20 cards; a React single-page app — needs routing tricks on Pages and JavaScript for every page; a hand-written Markdown renderer — brittle for tables and nested lists.
- **D-2** The site's code lives in `site/` at the repo root, outside `plugins/`. Why: an installed plugin copies its whole folder (marketplace `CLAUDE.md` Layout), so site code there would ship to every consumer. Rejected: `plugins/sdd/site/` — copied on install.
- **D-3** A `pages.yml` GitHub Actions workflow builds on every push to `main` and every pull request, and deploys to Pages only from `main`. The owner sets Settings → Pages → Source to "GitHub Actions" once. Why: the site follows `main` with no manual step (AC-30), and a broken build fails the PR before it lands (AC-31). Rejected: a committed `gh-pages` branch — generated files in git history, and a second branch to keep in step.
- **D-4** Install commands name the marketplace by its HTTPS URL (5.2). Why: it clones for any visitor with no SSH key or credentials, since the repo is public. Rejected: the `owner/repo` short form — Claude Code tries SSH first (plan 3.8 of the `sdd-plugin` tooling plan), which fails for visitors with no GitHub SSH key; the `github-as-anon` SSH alias — exists only on the owner's machine.
- **D-5** Search runs fully in the browser over the index built at deploy time, and versions and tag dates are read at build time. Why: Pages has no backend, and browser calls to the GitHub API are limited to 60 an hour per visitor without a login. Rejected: GitHub code search from the browser — needs a login; search by meaning — a ~25 MB model download, on the Later list (3.1).

## 11. Open questions

_None._
