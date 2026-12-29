# 0002. Prove the domain with a temporary DNS record

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Let's Encrypt wants proof that a domain belongs to the owner. Nothing at home should have to be reachable from the internet, and one wildcard certificate keeps the names of the services out of public lists.

## Decision

Sigillum puts a temporary record in the domain's DNS for each certificate (DNS-01), first at Cloudflare only.

## Options considered

| Option | Good | Bad |
|---|---|---|
| A temporary DNS record (DNS-01) | No open port, and it works for wildcards | Needs a key that can change the domain's DNS |
| One lasting DNS record (DNS-PERSIST-01) | No DNS key on the server | Not available yet at Let's Encrypt |
| A file on a web server (HTTP-01) | No DNS key | Needs an open port, and gives no wildcards |

## Consequences

- Whoever has the DNS key can redirect the whole domain. The README advises a separate domain for the homelab.
- Sigillum only touches records that it made itself, and their names start with `_acme-challenge`.
- The part that proves the domain is separate, so the lasting record can replace it as soon as Let's Encrypt offers it.
