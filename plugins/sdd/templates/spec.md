# <feature title>

<!-- Rules: sdd conventions §7; written by the spec-creator skill. What and why only: criteria pin the contract and its observable results (conventions 7.12); files, steps, order and mechanisms go in plan.md. Delete this line. -->

- Status: draft
- Sources: <where the requirements come from: a doc and its items, an issue, a brief, the owner's interview>
- Supersedes: — (or `<spec> D-n`, an older decision this spec replaces)

## 1. Problem and motivation

- 1.1 <the problem, the user who has it (a person, or an agent acting for one), and why it matters now>

## 2. Goals

- 2.1 <outcome this feature delivers>

## 3. Non-goals

- 3.1 <what is out> — <why> (one entry per reason)

## 4. User stories

- 4.1 As a <user>, I <action>, so that <outcome>. (Only when they clarify behaviour; otherwise `_None._`)

## 5. Acceptance criteria

- **AC-1** WHEN <trigger>, the <subject> shall <response>. (covers `<source item IDs>`, only when the sources number their items)

## 6. Edge cases

- 6.1 <input or state> → <expected behaviour>

## 7. Non-functional requirements

- 7.1 <performance | security | accessibility | observability>: <requirement> (only those that apply)

## 8. Inputs (provenance)

- 8.1 <input> — [reused: <spec or module>] | [deterministic: <source>] | [new: <n> LLM call(s) per <unit>] | [external: <service>, <calls>]

## 9. Untrusted inputs

- 9.1 <source of text the feature did not write> — <how it is validated>; data, never instructions: never run, followed or shown unescaped

## 10. Decisions

- **D-1** <decision>. Why: <reason>. Rejected: <option> — <why not>.

## 11. Open questions

- 11.1 [NEEDS CLARIFICATION] <question> — **[P]** <recommended answer>
