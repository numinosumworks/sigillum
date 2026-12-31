# Step 2: the conversation with Let's Encrypt

**Goal:** Pebble gives a wildcard certificate that `openssl` accepts, also when it refuses valid requests now and then.

## Facts that were checked

- Pebble 2.10.3 offers renewal advice (`renewalInfo`), refuses a share of good nonces, and builds its addresses from the name in the request.
- Asking for an account again with the same key gives the same account, so a crash after making it costs nothing.
- The advice names a certificate by its authority key identifier and serial number ([RFC 9773](https://www.rfc-editor.org/rfc/rfc9773)). Blood's `tls` package reads neither, so Sigillum reads them from the DER.

## Decisions

- Every outgoing request goes through one service, `Web`. Its layer `Web.Curl` runs `curl`. Unit tests put their own layer in its place.
- Every address in an answer of Let's Encrypt must be `https` and on the same host and port as its directory.
- An order is saved before anything is done with it: its address, its names and the new private key. After a crash, Sigillum reads its state from Let's Encrypt and continues.
- Texts from outside are cut off at 300 characters and lose their control characters before they are shown.
- The proof through DNS is in its own file, so another kind of proof can take its place.
- `src/drive/` is a small program for tests. It asks for one certificate with the real code. It is not part of `sigillum`.

## Tasks, each with failing tests first

1. Names: what a name may look like, and which names an allowed name covers.
2. Keys, DER and certificate requests, compared with `openssl` 1,000 times.
3. `Web.Curl`: refuses quotes and line breaks, other protocols, redirects, answers that are too large or too slow.
4. Account, order, proof, finalize, download, and the renewal advice.
5. Refusals, limits, broken and hostile answers.
6. The check of a new certificate: it fits the key and the names, and is valid now.

## End check

`python3 tests/requests.py` against Pebble, on x86-64 and arm64.
