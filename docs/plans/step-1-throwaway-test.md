# Step 1: throwaway test

**Question:** can Blood make keys, requests and signatures that `openssl` accepts, and get a certificate from Pebble when `curl` makes the connections?

## Decisions

- The program is in `proof/`, apart from `src/`, with its own package and only Blood's `tls` package.
- `tls` makes the public key and the ECDSA signature. It has no writer for certificate requests, so the proof writes that DER itself.
- The key goes into a file as PKCS#8, the form that Nekyia reads.
- `curl -q --config -` gets everything through its input. The signed message goes in as a file, because it has quotes.

## Tasks

1. `proof samples FOLDER COUNT` writes keys, requests, messages and signatures. `proof/run.py` lets `openssl` check each of them: the key (`pkey -check`), the request (`req -verify`, with its names), the signature (`dgst -verify`), and that all keys differ.
2. `proof get DIRECTORY NAME DNS CA FOLDER` gets a certificate from Pebble, with Pebble's own test DNS server. `openssl verify` checks it, and that it fits the key.

## End check

`python3 proof/run.py target/proof PEBBLE_FOLDER 1000`, in a container on the Mac and on GitHub for both processors.
