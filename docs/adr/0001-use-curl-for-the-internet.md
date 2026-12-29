# 0001. Use curl to reach the internet

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Let's Encrypt and Cloudflare are only reachable over the internet, and Blood's unaudited encryption must stay off it (BL4). A product should also be one program (L1).

## Decision

Sigillum calls the program `curl` for every connection to the internet. This is an exception to L1.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Call `curl` | Widely used encryption, already on most servers | A second program |
| Blood's own encryption, only for outgoing connections | One program | Breaks BL4 for the connection that carries the DNS key |
| Steer an existing tool, such as `lego` | Little work | Mostly not a Blood project, and harder to explain failures |

## Consequences

- The DNS key goes to `curl` through its input, never as an argument, because other users of the server can see arguments (S7).
- The installation checks that `curl` is there.
- When Blood's encryption is audited, this decision is looked at again.
