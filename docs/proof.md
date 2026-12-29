# Results of the throwaway test

Can a program in Blood get a certificate, when `curl` makes the connections? The program is in [`proof/`](../proof), and the test is `proof/run.py`. The owner removes both.

**Yes.** All parts passed with the first approach, so the work goes on and `openssl` is not needed as the fallback of [decision 0003](adr/0003-make-private-keys-in-blood.md).

| Question | Result on 29 December 2026 |
|---|---|
| Does `openssl` accept the keys, requests and signatures? | Yes, 1,000 of each. All keys differ, and `openssl` refuses each signature for a changed message |
| Does Pebble accept the signed messages? | Yes, while it refused 30% of the valid ones on purpose |
| Does Pebble give a certificate? | Yes, for `*.home.example`. `openssl` accepts it, and it fits the key |

It ran with Blood 0.0.26, Pebble 2.10.3 and OpenSSL 3.5.10, in a container with Debian 13 on arm64. The workflow `proof` runs the same test on x86-64 and arm64.

## What we learned

- Blood's `tls` package makes the public key and the signature. Certificate requests need our own writer for DER, about 40 lines.
- `curl` takes everything through its input. The signed message goes in as a file, because it has quotes.
- Pebble marks the names in the certificate as critical, because it leaves the common name empty.

## What this does not prove

Blood's code for keys is not audited. These tests find wrong results, not keys that are easier to guess than they should be.
