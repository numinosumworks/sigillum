<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/sigillum-disc.svg" alt="Sigillum mandala: a wax seal with a keyhole" width="160">
</p>

# Sigillum

Certificates for homelabs, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: planned.** There is no design and no code yet. [Tinctura](https://github.com/numinosumworks/tinctura) and [Nekyia](https://github.com/numinosumworks/nekyia) are built first.

## What it will do

Sigillum requests certificates for your own domain, renews them in time and hands them to the programs that need them, such as [Nekyia](https://github.com/numinosumworks/nekyia). Your devices then trust the services in your home without a warning.

It uses ACME, the open standard that Let's Encrypt also uses. It proves that a domain is yours through a DNS record, so nothing at home has to be reachable from the internet.

An agent does the work. Sigillum itself enforces what that agent may do, and risky steps need the owner's approval.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## Limits

- **For homelabs only.** It is not meant for production or for large companies.
- **You need a domain of your own,** at a DNS provider that Sigillum supports.
- **The key for your DNS is powerful.** Whoever has it can change the domain, so a separate domain for the homelab is the safest choice.
- **Blood is in early pre-alpha** and changes often.

## Open questions

The design has to answer these first:

- How it reaches Let's Encrypt and the DNS provider without using Blood's unaudited encryption on the internet (rule BL4). The proposal is to call `curl`, which needs an exception to L1
- Which DNS providers the first version supports. Cloudflare is the proposed first one
- Where private keys and the DNS key are kept, and how an agent is kept away from them
- How it hands a new certificate to Nekyia and to other programs
- When it renews. Lifetimes are getting shorter, and Let's Encrypt can say when to renew (ARI)
- Whether one wildcard certificate is enough, so that public lists do not show which services you run

## Documents

| Document | What it holds |
|---|---|
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Sigillum* is Latin for seal. A seal shows who something comes from and that nobody has changed it, which is what a certificate does. Alchemists closed their vessel with the seal of Hermes, where "hermetically sealed" comes from.

Sigillum is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Rubedo](https://github.com/numinosumworks/rubedo), [Rosarium](https://github.com/numinosumworks/rosarium) and [Vas](https://github.com/numinosumworks/vas). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
