# Step 4: Storing, handing over and renewing

**Goal:** a program that reads the files all the time never sees a key and a certificate that do not belong together, and every certificate is renewed in time.

## Facts that were checked

- Nekyia reads `NAME.crt` with `NAME.key`, or a folder with `fullchain.pem` and `privkey.pem`, directly inside `/etc/nekyia/certificates`. It looks every few seconds, and refuses a pair that does not belong together.
- [Rule L8](https://github.com/numinosumworks/.github/pull/7) says that Sigillum writes in `/etc/nekyia/certificates/sigillum-NUMBER/`, for the group `nekyia-keys`, and cannot change what the owner put beside it. The owner approved the agreement on 29 December 2026.
- A rename replaces a link in one single step. Two files can never be replaced in one step.

## Decisions

- **One file** in the data folder has the certificate, its key and a checksum, so that they always belong together there.
- **Goals decide.** What somebody asked for is on disk, and Sigillum compares it with what it has every second. After a crash or a restart, it simply goes on.
- **When to renew:** at a fixed moment inside the window that Let's Encrypt advises, or when a third of the time is left. Advice for a moment after the last sixth is ignored.
- **After a failed attempt:** 5 and 15 minutes, 1, 3 and 6 hours. A change by the owner starts at once.
- **Handing over:** both files go into a new hidden folder `.vNUMBER`. Then the link `current` moves to it in one step. `fullchain.pem` and `privkey.pem` are links through `current`. A program that opens `current` once always gets a pair. One that opens the two names one after the other can get the old and the new one, when the change falls exactly between, so it must check the pair and read again, as Nekyia does.
- **A changed or missing file** is written again, at most twice an hour. After that it is only reported.
- **A real certificate never becomes a test certificate,** because every app would break.

## Tasks, each with failing tests first

1. When to renew, as a function without side effects.
2. Handing over, repairing, and links that somebody planted.
3. Groups that agents or people are in are refused.
4. The reader test, three weeks without internet, and the emergency stop, against Pebble.

## End check

`blood test`, and `python3 tests/server.py` on x86-64 and arm64.
