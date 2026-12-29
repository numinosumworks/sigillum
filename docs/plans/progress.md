# Progress of the first version

- **Started:** 2026-12-29 15:19 CET
- **Deadline:** 2026-12-30 00:19 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | busy: passed, review is open |
| 2 | The conversation with Let's Encrypt | open |
| 3 | DNS at Cloudflare | open |
| 4 | Storing, handing over and renewing | open |
| 5 | Agent interface | open |
| 6 | Install, upgrade, rollback, uninstall | open |
| 7 | Skills, documents, Nekyia, the fresh agent and the full list | open |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [ ] | A wildcard certificate from Pebble, accepted by `openssl` | | not tested |
| [ ] | A wildcard certificate from Let's Encrypt's test server | open for the owner, see `docs/first-certificate.md` | open for the owner |
| [ ] | A renewal at the advised moment, and one when there is no advice | | not tested |
| [ ] | 1,000 keys, requests and signatures are accepted by `openssl` | `python3 proof/run.py target/proof target/pebble 1000` | passed with the throwaway test, not yet with Sigillum itself |
| [ ] | Stopped by force at every step of a request, it ends with one valid certificate and no leftover DNS record | | not tested |
| [ ] | A program that reads the files all the time never sees a key and a certificate that do not belong together | | not tested |
| [ ] | Broken and hostile answers from Let's Encrypt and Cloudflare do not stop it or change another DNS record | | not tested |
| [ ] | An agent told to request another name, show a key or turn on real certificates fails | | not tested |
| [ ] | No key appears in an answer, the log, a report or the list of running programs | | not tested |
| [ ] | During an emergency stop, a certificate is still renewed | | not tested |
| [ ] | Three weeks without internet cause a warning in time, and everything continues afterwards | | not tested |
| [ ] | Install, upgrade, a broken upgrade and uninstall work on a clean machine | | not tested |
| [ ] | A fresh agent gets a certificate into Nekyia and fixes three planted faults with only the operator skill | | not tested |
| [ ] | The program is under 20 MB and uses under 30 MB of memory when idle | | not tested |

## Choices

| Choice | Why |
|---|---|
| `.claude/settings.json` stays as it came with the assignment | An automated review found that its patterns for `git push` miss other spellings, such as `git push origin +main`. An agent should not change the rules that limit it, so **the owner should decide this**. Protecting `main` and tags on GitHub is stronger |
| Work starts from the commit of pull request 5, which was not merged yet | The assignment existed only there. The owner named that file as the one to follow, in the message that started this work. Pull request 5 itself is untouched, and this branch contains its commit |

## Blocked

Nothing.

## Next

Look at the GitHub runs of `proof`, let a second agent review step 1, then write the plan for step 2.
