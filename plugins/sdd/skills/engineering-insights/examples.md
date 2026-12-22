# Examples: does it clear the bar?

**Illustrative only.** These show the shape of good and bad entries. They are NOT facts about any repo: the paths, numbers and errors are made up.

## Too vague → specific
❌ "The payments API can be slow"
- **YYYY-MM-DD**: `list_charges()` times out after ~60 s when asked for more than ~2 years of charges. Fetch in 6-month pages and merge into the local cache. Why: the API has a fixed request timeout. Ref: `api/src/payments/client.py:42`

❌ "Be careful with currency codes"
- **YYYY-MM-DD**: The sandbox account names euro balances `EUR.s`, not `EUR`. Resolve codes through `currency.resolve()` before any API call. Why: account-specific suffixes. Ref: `api/src/payments/currency.py:17`

## Skip these
- "Use type hints and small functions." The model already knows it.
- "Never send live payments from tests." That's already in CLAUDE.md. If it bit you anyway, promote it instead of duplicating it.
- "Added retry and backoff to the sync job." It's a task log; the git log and the spec hold it.
- "The MCP client probably caches tool lists." It's an unverified guess, so write it as an Open Question: "Unverified: the client seems to cache the MCP tool list until restart. Check after adding a tool."

## One shape per section
- What Doesn't Work: **YYYY-MM-DD**: Running the image's worker on Python 3.13 fails to import the PDF library. Stay on 3.12 in the worker image. Why: no 3.13 wheel. Ref: `worker/Dockerfile:8`
- Recurring Errors & Fixes: **YYYY-MM-DD**: `connection refused` on the first call after a container start. Wait for the service's health check before any request. Why: the service starts asynchronously. Ref: `api/src/payments/client.py:30`
