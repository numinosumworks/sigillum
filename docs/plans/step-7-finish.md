# Step 7: Skills, documents, Nekyia, a fresh agent and the full list

**Goal:** each point of "Testing and when it is done" in [the design](../design.md) has a command and a real result.

This plan was written on 2026-12-29 after a part of the work was done, and not before it, as the assignment asks.

## Decisions

- **`docs/tools.md` is made from the program** by `tools/make-docs.py`, and `tools/check.sh` fails when it is out of date.
- **`tools/check-errors.sh`** fails when a code of the program is missing in `docs/errors.md`.
- **The test with Nekyia uses the real program,** at commit 689fb7a, with both installed as services. Nothing in Nekyia changes.
- **The fresh agent gets only the operator skill** and a shell as a user without rights. A script decides whether it passed, not its own report.
- **Each reviewer is new,** did not write the code, and writes tests from the design before reading the code.

## Tasks

1. Skills, `docs/tools.md`, `docs/errors.md`, README and `docs/first-certificate.md`.
2. `tests/nekyia.py`: visits during a renewal, and an agent that tries to read the key.
3. `tests/fresh.py` and [evals/fresh-agent.md](../../evals/fresh-agent.md).
4. Reviews of steps 2 and 3, 4 and 5, and 6 and 7. Repair what they find, with their tests.
5. The full list in [progress.md](progress.md), and the text of the pull request.

## End check

`tools/check.sh` and every workflow on the last commit, on x86-64 and arm64, and no serious fault left in the last review.
