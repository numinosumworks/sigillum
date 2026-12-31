# 0006. Repair damaged files during the emergency stop

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

Rule R5 says that the emergency stop also stops automatic repairs. [Decision 0005](0005-renew-during-the-emergency-stop.md) makes an exception for renewing only. Sigillum also does this during a stop:

- It writes files at a program again when somebody damaged them.
- It gets a new certificate, with the same names, when its own stored copy is damaged.

A review by a second agent found that no decision allows this.

## Decision

Both repairs go on during the emergency stop, because they are part of keeping a certificate that exists working. At most two repairs of the same thing in an hour stay the limit. Nothing new is requested.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Keep repairing | Apps keep working during a long stop | A second exception to R5. When the repair itself is the problem, `pause` does not stop it, only the limit does |
| Stop repairing too | R5 has only the exception of 0005 | A damaged file breaks an app until the owner lifts the stop |

## Consequences

- Only the owner can accept this. The code already works this way.
- If accepted, RULES.md needs the exception to R5.
- If rejected, two places change: `wanted_now` in `src/renew.blood` and `deliver_one` in `src/deliver.blood`.
