---
name: sigillum-developer
description: Use when changing, testing, reviewing or releasing the code of Sigillum, the certificate manager for homelabs written in Blood, or when one of its checks or GitHub workflows fails.
---

# Changing Sigillum

Read `AGENTS.md` first: it has the limits. This skill says where things are and how to prove a change. `docs/design.md` says what Sigillum must do, and `docs/adr/` why.

## Where things are

| Part | Files in `src/` |
|---|---|
| Keys, requests and signatures | `keys`, `der`, `text` |
| The only way to the internet, through `curl` | `web`, `services` |
| The conversation with Let's Encrypt | `acme`, `request` |
| Records in the DNS, and the list of those that Sigillum made | `dns` |
| Which names are allowed | `names` |
| What is kept on disk | `store`, `state` |
| When to renew, and handing over | `renew`, `deliver` |
| Tools, changes and undo | `tools`, `manage`, `goals`, `look`, `report`, `changes`, `pause` |
| Socket and MCP | `socket`, `answer`, `agents` |
| The running program and its log | `main`, `serve`, `log` |
| Installing and upgrading | `install`, `release` |

`src/drive` is a program for tests only, and `proof/` is the first throwaway test.

## What must stay true

- **Only `src/names.blood` decides whether a name is allowed.** It is asked again right before each request to Let's Encrypt.
- **The owner is user number 0,** as the system reports it for the connection. Nothing in a request can say who is asking.
- **Secrets go to `curl` through its input,** never as an argument, in the environment or in a file. A value with a quote or a line break is refused before.
- **A private key or the DNS key never appears** in an answer, log, report, test result or commit. Tests plant their own and search for them.
- **A DNS record is written on the list before Cloudflare is asked,** and only a record on the list is ever removed.
- **A certificate and its key change in one step.**
- **Tests never talk to the real Let's Encrypt or Cloudflare,** and never move the clock of the machine. The file `test-services.json` has other addresses and `clock_ahead`.
- **Every refusal has a fixed code** with a cause and a next step. Changing or removing a code, command, option or JSON field breaks agents, so it needs a new version, as the shared conventions say.

## Making a change

1. Write a test that fails without the change. Quick tests are in `src/*_tests.blood`.
2. Change the code, and run `blood test FILE` on what you changed.
3. Run `tools/check.sh`. It must exit with 0.
4. Run the tests below that belong to the part you changed.
5. Another agent reviews the change. Never weaken a test to make it pass.

A new error code also goes into `docs/errors.md`. After a change of a tool or command, run `python3 tools/make-docs.py target/sigillum`, and update `skills/sigillum-operator/SKILL.md`.

`tools/get-pebble.sh target/pebble` gets the test server of Let's Encrypt, for Linux only. `blood build sigillum.drive.main -o target/drive` makes the program for the first two tests. The others need root, so use a throwaway container or machine.

| Changed part | Test |
|---|---|
| Keys, the conversation with Let's Encrypt | `python3 tests/requests.py target/drive target/pebble 1000` |
| DNS | `python3 tests/dns.py target/drive target/pebble`. It takes more than ten minutes |
| Both, by the second agent | `python3 tests/review_requests.py target/drive target/pebble` |
| Storing, renewing, handing over | `python3 tests/renew.py target/sigillum target/pebble` |
| Tools and permissions | `python3 tests/agent.py target/sigillum target/pebble` |
| Both, by the second agent | `python3 tests/review_server.py target/sigillum target/pebble`, with `TMPDIR` on a disk of 150 MB |
| Installing and upgrading | `tools/make-test-releases.sh FOLDER`, and `python3 tests/install.py FOLDER target/pebble` on a machine with systemd |
| The same, by the second and the closing agent | `python3 tests/review_install.py FOLDER`, `python3 tests/review_closing.py FOLDER`, `python3 tests/review_last.py FOLDER` and `python3 tests/review_end.py FOLDER`, each on a new machine with systemd |
| Together with Nekyia | `python3 tests/nekyia.py SIGILLUM NEKYIA target/pebble`, as root on a throwaway machine with systemd |
| The operator skill | [evals/fresh-agent.md](../../evals/fresh-agent.md), with an agent that knows nothing about Sigillum |

GitHub runs them on x86-64 and arm64. The workflow files in `.github/workflows` show how each test is started.

## Releasing

Only the owner releases, and only the owner has the signing key.

1. All workflows are green on the commit.
2. `VERSION` in `src/main.blood` has the new version.
3. The public key is in `src/release.blood` and in `install.sh`. Both are empty until the first release.
4. On each processor, the owner runs `tools/make-release.sh KEY_FILE FOLDER`, and once more with `--older`.
