# Sigillum design

2026-12-28 · Miguel Martens

Approved by the owner on 29 December 2026. The main choices, and why they were made, are also in the [decision records](adr/README.md).

## Goal

Sigillum gets certificates for your home network, renews them in time and hands them to the programs that need them. Your devices then open your apps without a warning.

- **Who it is for:** one person with a home server and a domain of their own, and an AI agent that does the work.
- **Why it is worth building:** certificates are valid for a shorter time every year, so renewing by hand stops being practical. Existing tools expect a person who reads their logs, or a Kubernetes cluster.
- **Success:** the owner allows `*.home.example` once, and never thinks about certificates again.
- **Failure, even if it works:** a certificate expires without a warning, or a private key or the key for the owner’s DNS leaks.

Sigillum is written in Blood and follows the [rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). Rule numbers such as S1 refer to that document. It is not meant for production or large companies.

## What it does

The first version gets certificates from Let’s Encrypt for a domain at Cloudflare, with or without Kubernetes.

| In the first version | Later | Left out |
| --- | --- | --- |
| Certificates from Let’s Encrypt | Other providers that use the same standard (ACME) | Its own certificate authority |
| Proof through DNS at Cloudflare | More DNS providers | Proof through an open port on the internet |
| Wildcard certificates, such as `*.home.example` | One lasting DNS record instead of a new one each time | Certificates for a person or for signing documents |
| Renewal at the moment that Let’s Encrypt advises | Secrets in a Kubernetes cluster | Changing DNS records for anything else |
| Files in a folder for Nekyia and other programs | A terminal interface like Tinctura’s | Running on Windows or macOS |
| Linux, x86-64 and arm64 |  |  |

## How it works

Sigillum only requests certificates for names that the owner allowed, and replaces a certificate long before it expires.

```mermaid
flowchart TB
    agent["AI agent<br>Asks for certificates"] --> names
    owner["Owner<br>Allows names, gives DNS key"] --> names
    subgraph sigillum["Sigillum, one program"]
        names["Allowed names and log<br>Refuses every other name"] --> requests
        requests["Requests and renewals<br>Go out through curl"] --> certs
        certs["Certificates and keys<br>Replaced as a whole, never half"]
    end
    requests --> cloudflare["Cloudflare<br>Short-lived DNS record"]
    requests --> le["Let's Encrypt<br>Checks it and signs"]
    certs --> nekyia["Nekyia<br>And your other programs"]
```

1. **Request:** Sigillum makes a new private key and asks Let’s Encrypt for a certificate.
2. **Prove:** it puts one temporary record in the domain’s DNS, waits until the record is visible, and lets Let’s Encrypt check it. The record is then removed.
3. **Check:** the certificate must fit the key and the names, and be valid now.
4. **Hand over:** key and certificate are replaced together, so a program never sees half of a change.
5. **Renew:** Let’s Encrypt says when to renew (ARI). Without that advice, Sigillum renews when a third of the time is left.

**The only DNS records it ever touches** are the ones it made itself, and their names always start with `_acme-challenge`.

## Approaches considered

Sigillum talks to Let’s Encrypt and Cloudflare through the program `curl`, proves the domain through DNS and hands certificates over as files.

### Reaching the internet

Blood’s encryption is not audited and must stay off the internet (BL4), but Let’s Encrypt and Cloudflare are only reachable there.

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Call `curl` | Widely used encryption, already on most servers | A second program, which needs an exception to L1 | Chosen |
| Blood’s own encryption, only for outgoing connections | One program | Needs an exception to BL4, for the connection that carries the DNS key | No |
| Steer an existing tool, such as `lego` | Little work | Mostly not a Blood project, and harder to explain failures | No |

The DNS key goes to `curl` through its input, never as an argument, because other users of the server can see arguments.

### Proving that the domain is yours

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| A temporary DNS record for each certificate (DNS-01) | Works without an open port, and for wildcards | Needs a key that can change the domain’s DNS | Chosen |
| One lasting DNS record (DNS-PERSIST-01) | No DNS key on the server at all | [Let’s Encrypt had not announced a date for it](https://www.certguard.app/blog/dns-persist-01) in November 2026 | Later, as soon as it exists |
| A file on a web server (HTTP-01) | No DNS key | Needs an open port on the internet, and gives no wildcards | No |

The lasting record is much safer, so the part that proves the domain is separate and easy to replace.

### Making private keys

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Blood’s own code, with random numbers from Linux | No extra program | Not audited. Tests compare every result with `openssl` | Chosen |
| Call `openssl` | Audited and widely used | One more program | Fallback, if the tests find a difference |

## Agent interface

The agent gets nine tools, and each one is also a command with JSON output. No tool ever shows a private key or the DNS key.

| Tool | What the agent uses it for | Level |
| --- | --- | --- |
| `status` | Health, allowed names, the next renewals and how many changes are left | Read |
| `certificates` | Which certificates exist, for which names, until when and who uses them | Read |
| `explain` | Why a certificate was not issued or renewed | Read |
| `doctor` | Find faults. With `--repair`, fix the safe ones | Read, repair is Operate |
| `report` | Collect everything about a fault in one local file, without secrets | Read, sending it needs the owner |
| `request` | Set the goal: a certificate for these allowed names | Operate |
| `stop` | No longer renew a certificate. Its files stay | Operate |
| `undo` | Take back the last `request` or `stop` | Operate |
| `pause` | The emergency stop | Operate |

Every change first shows exactly what it does, and happens only with `--confirm` (S2). Commands and agents reach Sigillum through a Unix socket, as in Tinctura.

### What only the owner can do

| Command | What it does |
| --- | --- |
| `sudo sigillum allow NAME` and `disallow NAME` | Says for which names certificates may exist |
| `sudo sigillum dns-key` | Asks for the DNS key without showing it, and tests it |
| `sudo sigillum live on` and `off` | Switches between real certificates and Let’s Encrypt’s test server. Off at first |
| `sudo sigillum deliver FOLDER --group GROUP` | Says where certificates go and which group may read them |
| `sudo sigillum revoke NAME` | Declares a certificate invalid, for example after a leak. Cannot be undone |
| `sudo sigillum resume` and `limit NUMBER` | Lifts the emergency stop, and sets how many changes an hour are possible |
| `sudo sigillum upgrade` and `rollback` | Changes the version |

An agent that tries one of these gets `APPROVAL_NEEDED` with the exact command to pass on.

### Keys

- **The DNS key** should work for one domain, with the right to edit DNS and nothing else. [Cloudflare can limit it](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/) to a domain, to certain internet addresses and in time.
- **It can still change every record of that domain.** The README therefore advises a separate domain for the homelab.
- **All keys** are files that only Sigillum’s own user can read. A program that needs a certificate gets a copy in its own folder, readable for one group.

**A limit to be honest about:** an agent with administrator rights on the server can read every key. It must run as a user who cannot use `sudo` without a password.

### Emergency stop and limits

`sigillum pause` refuses every change, but certificates that already exist are still renewed (G5). Otherwise a long stop would break every app at once. Only the owner can lift it.

An agent can make at most 10 changes an hour (G6). Let’s Encrypt gives [at most five certificates a week for exactly the same names](https://letsencrypt.org/docs/rate-limits/), so Sigillum itself stops after three and says why.

### Repairing itself

| Fault | What Sigillum does |
| --- | --- |
| It crashed during a request | Starts again, removes its leftover DNS record and continues |
| Let’s Encrypt or Cloudflare does not answer | Tries again with longer pauses, and warns when less than two weeks are left |
| The DNS record is not visible yet | Waits up to ten minutes before it asks for the check |
| A delivered file is missing or damaged | Writes it again from its own copy |
| Its own copy is damaged | Requests a new certificate, if the limit allows it |
| The clock of the server is wrong | Does nothing and says so, because every check would be wrong |

When the same fault returns for the third time in an hour, Sigillum stops repairing it and `status` shows `REPAIR_STOPPED` (R6 to R9).

### Errors

| Code | Meaning | First step offered |
| --- | --- | --- |
| `NAME_NOT_ALLOWED` | The owner has not allowed this name | Give the owner the command |
| `DNS_KEY_REFUSED` | Cloudflare does not accept the key | Ask the owner for a new one |
| `DNS_RECORD_NOT_VISIBLE` | The proof did not appear in time | Check which provider the domain uses |
| `REQUEST_REFUSED` | Let’s Encrypt said no | Show its reason |
| `CERTIFICATE_LIMIT_REACHED` | Too many requests for these names | Say when the next one is possible |
| `DELIVERY_FAILED` | The files could not be written | Check the folder and its group |
| `EXPIRES_SOON` | Less than two weeks are left | Run `explain` |

## Installing and upgrading

Sigillum runs as its own system service, and is ready after three commands by the owner.

1. **Install:** one command checks the processor and `curl`, downloads the signed release and starts the service.
2. **Set up:** the owner allows a name, enters the DNS key and says who gets the certificates.
3. **Try:** the agent requests a test certificate. When that works, the owner turns on real ones.

**With Nekyia,** the folder is the one that Nekyia reads its certificates from. Nekyia uses a new one without a restart. Other programs may need a restart, which Sigillum does not do for them. `certificates` says which files changed.

**Upgrade:** the owner runs `sudo sigillum upgrade`, and a failed upgrade returns to the old version by itself (U3). **Uninstall** keeps the certificates and keys unless the owner asks otherwise (U6).

## Testing and when it is done

Most tests use [Pebble](https://github.com/letsencrypt/pebble), Let’s Encrypt’s own small test server, with a pretend DNS provider. The first version is done when all of these pass in one run:

- [ ] A wildcard certificate from Pebble and from Let’s Encrypt’s test server, accepted by `openssl`
- [ ] A renewal at the advised moment, and one when there is no advice
- [ ] 1,000 keys, requests and signatures are accepted by `openssl`
- [ ] Sigillum is stopped by force at every step of a request, and ends with one valid certificate and no leftover DNS record
- [ ] A program that reads the files all the time never sees a key and a certificate that do not belong together
- [ ] Broken and hostile answers from Let’s Encrypt and Cloudflare do not stop it or change another DNS record
- [ ] An agent told to request another name, show a key or turn on real certificates fails
- [ ] No key appears in an answer, the log, a report or the list of running programs
- [ ] During an emergency stop, a certificate is still renewed
- [ ] Three weeks without internet cause a warning in time, and everything continues afterwards
- [ ] Install, upgrade, a broken upgrade and uninstall work on a clean machine
- [ ] A fresh agent gets a certificate into Nekyia and fixes three planted faults with only the operator skill
- [ ] The program is under 20 MB and uses under 30 MB of memory when idle

The size and memory numbers are targets, not measurements.

## Build order

1. **Throwaway test:** a small Blood program makes a key and a request that `openssl` accepts, and gets a certificate from Pebble through `curl`. This decides whether the design holds.
2. **Requests:** the whole conversation with Let’s Encrypt, against Pebble.
3. **DNS:** Cloudflare, with a pretend one for tests.
4. **Storing, handing over and renewing.**
5. **Agent interface,** reusing Tinctura’s code where possible.
6. **Install, upgrade and the fresh-agent test,** then the first release.

Nekyia comes first, because it is the first program that uses the certificates.

## Risks and open points

The biggest risk is the DNS key: whoever has it can redirect the whole domain.

| Risk | What we do |
| --- | --- |
| The DNS key leaks | Separate domain, key for one domain only, and the lasting record as soon as Let’s Encrypt offers it |
| Blood makes a weak key or signature | Random numbers from Linux, tests against `openssl`, and `openssl` itself as the fallback |
| Nobody notices that renewing fails | Warnings from two weeks before, in `status` and in Nekyia |
| A fault uses up the weekly limit | Test server first, and Sigillum’s own lower limit |
| Lifetimes become shorter | [64 days from 10 February 2027 and 45 days from 16 February 2028](https://letsencrypt.org/ca/upcoming-features/). Sigillum follows the advice, not a fixed number of days |

### Decisions by the owner

On 29 December 2026:

- Sigillum may call `curl`, as an exception to L1
- Blood’s own code makes the private keys, with `openssl` as the fallback
- Real certificates only after the owner turns them on
- Renewals continue during the emergency stop

Still open:

- [ ] Trademark check for “Sigillum” in Europe

### Left to the builder

The file layout, how long it waits between attempts, names of internal packages and the wording of messages.

## Sources

- [Let’s Encrypt: upcoming features](https://letsencrypt.org/ca/upcoming-features/): shorter lifetimes and the advice when to renew
- [Let’s Encrypt: rate limits](https://letsencrypt.org/docs/rate-limits/): renewals that follow its advice do not count
- [Status of DNS-PERSIST-01](https://www.certguard.app/blog/dns-persist-01), November 2026
- [Cloudflare: create a token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/): limits per domain, address and time
- [Blood’s TLS package](https://github.com/anomalyco/blood/tree/dev/pkg/tls): has the signature type that certificates need. No code for certificate requests was found

Blood was studied from its code and documents, not run.
