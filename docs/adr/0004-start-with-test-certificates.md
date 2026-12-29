# 0004. Real certificates only after the owner turns them on

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Let's Encrypt gives at most five certificates a week for exactly the same names, and lists every real certificate publicly. A mistake during the set-up could use up that limit.

## Decision

Sigillum starts with Let's Encrypt's test server. Only the owner can switch to real certificates, with `sudo sigillum live on`.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Test server first | Mistakes cost nothing | One more step for the owner |
| Real certificates at once | Works after one step | A fault can block new certificates for a week |

## Consequences

- Devices do not trust the test certificates, so the output must say clearly that they are only a test.
- Sigillum stops after three real certificates a week for the same names.
