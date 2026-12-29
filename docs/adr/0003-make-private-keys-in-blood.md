# 0003. Make private keys with Blood's own code

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Every certificate needs a private key and a signed request. Blood's cryptography is not audited, and a weak key would not be visible from outside.

## Decision

Blood's own code makes the keys and signatures, with random numbers from Linux. If a test finds a difference with `openssl`, Sigillum calls `openssl` instead.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Blood's own code | No extra program | Not audited |
| Call `openssl` | Audited and widely used | One more program |

## Consequences

- `openssl` must accept 1,000 keys, requests and signatures before the first release.
- The owner already approved `openssl` as the fallback. If it is needed, it is added to the exceptions in RULES.md.
