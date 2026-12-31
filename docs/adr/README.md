# Architecture decision records

The important choices in this project, and why they were made. How and when to write one, with a template, is in the [shared ADR instructions](https://github.com/numinosumworks/.github/blob/main/adr/README.md). Decisions that apply to every project are there too.

| Number | Decision | Status |
|---|---|---|
| [0001](0001-use-curl-for-the-internet.md) | Use curl to reach the internet | Accepted |
| [0002](0002-prove-the-domain-through-dns.md) | Prove the domain with a temporary DNS record | Accepted |
| [0003](0003-make-private-keys-in-blood.md) | Make private keys with Blood's own code | Accepted |
| [0004](0004-start-with-test-certificates.md) | Real certificates only after the owner turns them on | Accepted |
| [0005](0005-renew-during-the-emergency-stop.md) | Keep renewing during the emergency stop | Accepted |
| [0006](0006-repair-damaged-files-during-the-emergency-stop.md) | Repair damaged files during the emergency stop | Proposed |
