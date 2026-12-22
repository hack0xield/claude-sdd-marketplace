---
name: onion
description: Onion Architecture rules — four layers (domain, app, adapters, entrypoints), dependencies pointing inward, a port only when two real implementations exist, no I/O in the core, wiring only at the entrypoints, core tests with in-memory fakes at the ports. Use in a project that follows Onion, hexagonal (ports and adapters) or clean architecture, when adding, moving or wiring code, deciding where a class or function belongs, adding an external dependency (database, file store, HTTP API, broker, queue, CLI, MCP server), writing tests for core logic, or reviewing structure. Overrides generic "controller → service → repository" layering advice.
---

# Onion Architecture

Dependencies point inward. The core (`domain` and `app`) doesn't know that databases, files, HTTP, the clock or any vendor API exist. Outer layers depend on the core, never the other way round.

## The project decides first

Read the project's `CLAUDE.md` (the repo root's and the project folder's) before applying this skill. It may say:

- where each layer lives (folder or package names);
- which tool enforces the layer order;
- where the domain glossary is;
- which parts of the repo follow these rules and which don't;
- a rule it sets differently.

What the project says wins over this skill. When it says nothing, use the default layout below and say so in the plan or the report.

## Layers

| Layer | Holds | May import |
|---|---|---|
| `domain/` | Entities and value types, business rules, calculations, config validation. Pure computation. | The standard library and pure libraries (validation, numerics) |
| `app/` | Use cases, one per thing a user or a job asks for, and the ports they need, as interfaces. | `domain` |
| `adapters/` | Port implementations: database repositories, file stores, clients for other services, queues, renderers. | `app`, `domain`, any library |
| `entrypoints/` | HTTP API, CLI, MCP server, workers, scheduled jobs. The composition root: builds the adapters and passes them into use cases. | Everything |

Enforce the order with an import checker that runs with lint, so a wrong import fails the check:

- Python: an import-linter `layers` contract, `entrypoints > adapters > app > domain`.
- TypeScript: dependency-cruiser rules, or ESLint `no-restricted-imports` / `eslint-plugin-boundaries`.
- Java and Kotlin: ArchUnit. Go: `internal/` packages plus depguard.

When the contract fails, the code moves, not the contract.

## Rules

1. Ports live in `app/`, are owned by the use case that calls them, and are shaped by what it needs, not by the API of whatever sits behind them.
2. Add a port only when two real implementations exist: the database and the in-memory fake the tests use, a simulated and a live payment gateway. With one implementation, use a plain function or class, no interface.
3. No I/O below `adapters/`: no files, network, environment variables, clock or randomness in `domain/` or `app/`. Pass the time, IDs and seeds in.
4. Wiring happens only in `entrypoints/`. Constructor arguments are enough: no service locators, globals or DI frameworks.
5. Validation types in `domain/` (pydantic, zod, …) model values and config only. Transport models (HTTP request and response bodies, CLI argument shapes) live in `entrypoints/` and map to domain types.
6. Rules that protect money, data or safety live in the core, so no wiring can skip them. "Refunds never exceed the charge" is checked in the use case, not in the HTTP handler.
7. A pure implementation of a port (an in-memory simulator) may live in `domain/` or `app/`. An implementation that does I/O always lives in `adapters/`.
8. Adapters stay thin: translate and call. Logic found in an adapter moves inward.
9. Names in `domain/` and `app/` are the project's domain terms. If the project keeps a glossary, a new term goes into it first.

## Testing

- **Core** (`domain/`, `app/`): fast unit tests with in-memory fakes at the ports. No real database, network or external process, and no patching of the project's own internals (`mock.patch`, `jest.mock` of its modules).
- **Adapters**: a few integration tests against the real dependency, marked so they can be skipped where it isn't available.
- **Entrypoints**: a thin end-to-end layer per entrypoint, only for what the entrypoint itself does: parsing, status codes, wiring.
- **Golden results**: run the real use case with fake ports over fixed inputs and compare with a stored result.
- Test at the lowest level that proves the behaviour. Don't add a test that asserts what a kept test at the same or a lower level already asserts.
- Don't add a test whose assertions hold whatever the product code does: one that checks only a fake or a helper, library or framework behaviour, or a value the test itself set.
- Mark a test as slow when it starts a process or server, opens a socket, waits on a real timeout or computes for more than about 0.2 s on inputs it can't shrink, so the fast check can skip it.

## Shape

Python:

```python
# domain/order.py
@dataclass(frozen=True)
class Order:
    id: OrderId
    lines: tuple[Line, ...]
    def total(self) -> Money: ...

# app/ports.py
class OrderStore(Protocol):   # two implementations: SQLite, and the tests' in-memory fake
    def get(self, order_id: OrderId) -> Order | None: ...
    def save(self, order: Order) -> None: ...

# app/place_order.py
def place_order(store: OrderStore, draft: Draft, now: datetime) -> Order: ...

# adapters/sqlite_order_store.py
class SqliteOrderStore:       # satisfies OrderStore: maps rows, holds no business rules
    def __init__(self, path: Path) -> None: ...

# entrypoints/api.py — the composition root
store = SqliteOrderStore(settings.db_path)

@app.post("/orders")
def create(body: OrderIn) -> OrderOut:
    return OrderOut.from_domain(place_order(store, body.to_draft(), datetime.now(UTC)))
```

TypeScript has the same shape: `interface OrderStore` in `app/ports.ts`, `class PgOrderStore implements OrderStore` in `adapters/`, and the HTTP handler in `entrypoints/` building it and calling `placeOrder(store, draft, new Date())`.

## Scope

Not every part of a repo needs this. A small script, thin glue code or a prototype stays plain code; apply the port rule there only where a dependency really has two implementations. The project's `CLAUDE.md` says which parts follow these rules.
