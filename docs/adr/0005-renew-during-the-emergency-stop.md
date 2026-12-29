# 0005. Keep renewing during the emergency stop

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

An emergency stop must block all changes while the main job continues (G5). Renewing is both a change and the main job.

## Decision

`sigillum pause` refuses every change, but certificates that already exist are still renewed.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Keep renewing | Apps keep working during a long stop | Not everything stands still |
| Stop renewing too | Simple to explain | A forgotten stop breaks every app at once |

## Consequences

- A renewal during a stop may only use the names the certificate already has.
- Agents cannot use `stop` during the emergency stop, because it is a change.
