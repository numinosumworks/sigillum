<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/sigillum-disc.svg" alt="Sigillum mandala: a wax seal with a keyhole" width="160">
</p>

# Sigillum

Certificates for homelabs, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: built, not released.** It is tested with [Pebble](https://github.com/letsencrypt/pebble), a small server for tests that Let's Encrypt makes, and a pretend Cloudflare. It has not been used with a real domain yet: [the first certificate](docs/first-certificate.md) says how the owner does that. [Progress](docs/plans/progress.md) shows what is tested and what is open.

## What it does

Sigillum requests certificates for your own domain, renews them in time and hands them to the programs that need them, such as [Nekyia](https://github.com/numinosumworks/nekyia). Your devices then trust the services in your home without a warning.

It uses ACME, the open standard that Let's Encrypt also uses. It proves that a domain is yours through a DNS record, so nothing at home has to be reachable from the internet.

An agent does the work. Sigillum itself enforces what that agent may do, and risky steps need the owner's approval.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## How it works

1. **The owner** installs Sigillum, allows names such as `*.home.example`, enters the DNS key and says which program gets the certificates.
2. **An agent** requests a certificate for an allowed name. It sees a preview first, and then confirms it.
3. **Sigillum** proves through DNS that the domain is yours, gets the certificate, hands it over and renews it in time.

An agent can never see a key, request another name or turn on real certificates. The [operator skill](skills/sigillum-operator/SKILL.md) has all the steps.

## Install

There is no release yet. Until then, [the first certificate](docs/first-certificate.md) says how to build Sigillum on the server and install it with `sudo target/sigillum install`. The first release will come with `install.sh`, which checks the signature before anything runs. It needs Debian 12 or 13, or Ubuntu 24.04 or 26.04.

## Limits

- **For homelabs only.** It is not meant for production or for large companies.
- **You need a domain of your own,** with its DNS at Cloudflare. Other providers are not supported yet.
- **The key for your DNS is powerful.** Whoever has it can change the domain, so a separate domain for the homelab is the safest choice.
- **Blood is in early pre-alpha** and changes often.

## Documents

| Document | What it holds |
|---|---|
| [Design](docs/design.md) | What Sigillum does, how it works and when it is done |
| [Tools](docs/tools.md) | Every command, for agents and for the owner |
| [Error codes](docs/errors.md) | What each code means and what to do |
| [The first certificate](docs/first-certificate.md) | How the owner tries it with a real domain |
| [Operator skill](skills/sigillum-operator/SKILL.md) | For agents that run Sigillum |
| [Developer skill](skills/sigillum-developer/SKILL.md) | For agents that change Sigillum |
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Sigillum* is Latin for seal. A seal shows who something comes from and that nobody has changed it, which is what a certificate does. Alchemists closed their vessel with the seal of Hermes, where "hermetically sealed" comes from.

Sigillum is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Rosarium](https://github.com/numinosumworks/rosarium), [Vas](https://github.com/numinosumworks/vas), [Circulatio](https://github.com/numinosumworks/circulatio) and [Draconis](https://github.com/numinosumworks/draconis). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
