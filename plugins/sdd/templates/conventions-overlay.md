# Docs

This repo's overlay of the sdd conventions (the plugin's `docs/conventions.md`, cited as `conventions <n.n>`): its doc layout and the project slots of conventions 1.3. It adds to the rules there and never changes one.

## 1. Layout

`{{DOCS_ROOT}}/` is the architectural specification: what the product does and its overall structure. A feature gets a permanent spec (what and why) and a temporary plan (how), both under `{{SPECS}}/`.

| Path | Holds | IDs |
|---|---|---|
{{LAYOUT}}

## 2. Project specifics

Each item fills one slot of conventions 1.3. An item that says "base rule" leaves the slot to the conventions; replace it when this repo has its own answer.

- **2.1** Extra doc kinds (slot 1): base rule.
- **2.2** What counts as contract (slot 2, conventions 7.12): base rule.
- **2.3** What an input costs (slot 3, conventions 7.11): base rule.
- **2.4** The interview's "In this project, check" column (slot 4, `spec-creator` Interview): base rule.
- **2.5** EARS examples in this repo's domain (slot 5, conventions 7.10): base rule.
- **2.6** What `done` means for a stage (slot 6, conventions 4.1): base rule.
