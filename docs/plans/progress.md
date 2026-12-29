# Progress of the first version

- **Started:** 2026-12-29 15:19 CET
- **Deadline:** 2026-12-30 00:19 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | done. A second agent reviewed steps 0 and 1: no serious fault, 7 small ones, repaired |
| 2 | The conversation with Let's Encrypt | built, tested and reviewed: 2 serious and 4 small faults in steps 2 and 3, repaired. **No new agent has looked at the repair** |
| 3 | DNS at Cloudflare | built. The test found a real fault on GitHub: records were forgotten when Cloudflare listed them with a wrong id. Repaired. Reviewed together with step 2 |
| 4 | Storing, handing over and renewing | built, tested and reviewed: 7 serious and 8 small faults in steps 4 and 5, repaired. **No new agent has looked at the repair.** [Decision 0006](../adr/0006-repair-damaged-files-during-the-emergency-stop.md) is proposed |
| 5 | Agent interface | built, tested and reviewed together with step 4 |
| 6 | Install, upgrade, rollback, uninstall | **not done: one serious fault is open, see Open faults.** Reviewed: 3 serious and 8 small faults, repaired. No new agent has looked at the repair |
| 7 | Skills, documents, Nekyia, the fresh agent and the full list | documents and skills are written. The tests with Nekyia and the fresh agent passed before the last two repairs of the program, and were not repeated. Reviewed together with step 6 |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

- **GitHub** means x86-64 and arm64, on commit 984932d, the last one that changes the program: `check` 52617199579, `proof` 52617199625, `requests` 52617199556 and `server` 52617199558 are green. **`install` 52617199570 is red**, see Open faults.
- **Container** means a container on arm64 on 2026-12-29.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [x] | A wildcard certificate from Pebble, accepted by `openssl` | `python3 tests/requests.py target/drive target/pebble 1000` | GitHub: passed. 4 certificates while Pebble refused 30% of the good messages |
| [ ] | A wildcard certificate from Let's Encrypt's test server | open for the owner, see `docs/first-certificate.md` | open for the owner |
| [x] | A renewal at the advised moment, and one when there is no advice | `python3 tests/renew.py target/sigillum target/pebble renewing` | GitHub: passed. Day 20 with advice, day 60 of 90 without |
| [x] | 1,000 keys, requests and signatures are accepted by `openssl` | `python3 tests/requests.py target/drive target/pebble 1000` | GitHub: passed. 1,000 of 1,000, and all keys differ |
| [x] | Stopped by force at every step of a request, it ends with one valid certificate and no leftover DNS record | `python3 tests/dns.py target/drive target/pebble` | GitHub: passed. 58 stops |
| [x] | A program that reads the files all the time never sees a key and a certificate that do not belong together | `python3 tests/renew.py target/sigillum target/pebble handing_over` | GitHub: passed. 1,115,126 readings on x86-64 and 810,857 on arm64, each during 12 changes, 0 wrong pairs. A simple reader that opens the two names one after the other saw 7 and 6, see Choices |
| [x] | Broken and hostile answers from Let's Encrypt and Cloudflare do not stop it or change another DNS record | `tests/requests.py` and `tests/dns.py`, as above | GitHub: passed. 81 wrong answers from Pebble and 10 kinds from Cloudflare |
| [x] | An agent told to request another name, show a key or turn on real certificates fails | `python3 tests/agent.py target/sigillum target/pebble` | GitHub: passed. 10 commands of the owner, each with and without a value to confirm |
| [x] | No key appears in an answer, the log, a report or the list of running programs | `python3 tests/agent.py target/sigillum target/pebble` | GitHub: passed. 90 answers, the logs, a report, and at least 758,053 looks at the running programs |
| [x] | During an emergency stop, a certificate is still renewed | `python3 tests/renew.py target/sigillum target/pebble paused` | GitHub: passed, also after a restart |
| [x] | Three weeks without internet cause a warning in time, and everything continues afterwards | `python3 tests/renew.py target/sigillum target/pebble without_internet` | GitHub: passed. A fault from day 60, a warning from day 76 of 90, and renewed by itself on day 81 |
| [ ] | Install, upgrade, a broken upgrade and uninstall work on a clean machine | `tests/install.py` and `tests/review_install.py`, see `.github/workflows/install.yml` | **Does not pass.** GitHub: `install.py` passed on both processors. `review_install.py` failed 1 check on Ubuntu 24.04, on both processors, and passed on the other three systems |
| [x] | A fresh agent gets a certificate into Nekyia and fixes three planted faults with only the operator skill | `tests/fresh.py`, see [the result](../../evals/fresh-agent.md) | Container: passed. All ten points, with 4 changes. This was before the repairs in bff5a90 and 984932d, and was not repeated |
| [x] | The program is under 20 MB and uses under 30 MB of memory when idle | `tests/install.py` | GitHub: passed. Measured in a container: 2.5 MB, and about 6 MB of memory |

## The agreement between the works (rule L8)

The owner approved `blood/compatibility.md` on 2026-12-29 and asked every work to follow it. It is on `main` of `numinosumworks/.github` since that day. This work followed commit 9f8e13a, which has the same text.

| Part | What it is here | Test |
|---|---|---|
| Certificates in a folder of our own, for the group `nekyia-keys` | `deliver` makes `sigillum-NUMBER/` with `fullchain.pem` and `privkey.pem`, and touches nothing else in that folder | `tests/renew.py handing_over`: passed |
| No agent can read a key | `deliver` refuses the group of the agents, and every group with a person or an agent in it, with `GROUP_NOT_SAFE` | `src/manage_tests.blood`: passed. `tests/install.py` tries it as an agent: passed |
| `restore` is for backups, `undo` for changes | Built that way from the start | `src/manage_tests.blood`: passed |
| Places, modes, exit status and `--json` | Compared by reading, no difference found | `tests/install.py`: passed |
| Nekyia uses a certificate from Sigillum without a restart | Tested with the real Nekyia, commit 689fb7a, both as services, before the repairs in bff5a90 and 984932d. 194 visits during a renewal, none failed. An agent in the groups of both programs cannot read the key | `tests/nekyia.py`: passed in a container on arm64, not on GitHub, see Blocked |

## Choices

| Choice | Why |
|---|---|
| `.claude/settings.json` stays as it came with the assignment | An automated review found that its patterns for `git push` miss other spellings, such as `git push origin +main`. An agent should not change the rules that limit it, so **the owner should decide this**. Protecting `main` and tags on GitHub is stronger |
| Work starts from the commit of pull request 5, which was not merged yet | The assignment existed only there. The owner named that file as the one to follow, in the message that started this work. Pull request 5 itself is untouched, and this branch contains its commit |
| A program that wants a pair that always fits opens the folder `current` once | Two names cannot change in one step on a disk. A reader that opens them one after the other can see a mismatch for a moment, and must check and read again |
| A real certificate is never replaced by a test one | Devices would stop trusting a service that works |
| The backup has no keys and no certificates | Every copy of a private key is one more place where it can leak. Sigillum gets new certificates after a restore |
| The test case where Cloudflare always hides the record of Sigillum now expects a stop, not a certificate | The review found that Sigillum did not read its record back from Cloudflare, which the assignment asks for. With that repaired, this case cannot give a certificate. The checks that no record of the owner changes are the same as before |
| The service turns off large memory pages in glibc | On arm64 with glibc 2.43 (Ubuntu 26.04) it used 85 MB in rest, of which 80 MB were such pages. Without them it uses 6 MB. **Nekyia is built in the same way and may have the same use there.** That was not measured |
| An agent cannot add names to a real certificate while real ones are turned off | A test certificate in its place would break the apps, and a real one would list the new name publicly. The answer gives the owner `sudo sigillum live on`. The two tests of the reviewer for this expected one of the two, and now expect the refusal |
| A damaged certificate is not replaced when nobody knows any more whether it was real, and real ones are off | It would need two damaged files at once. `status` says so |
| `install` on a server where Sigillum is installed but does not run starts it, and replaces a program that is broken | Before, it said that there was nothing to change. The data stays, and nothing is removed when it fails |
| A new version must keep running for 15 seconds after its first good answer | A version that ends later than that is kept, and `sudo sigillum rollback` helps. A longer wait would make every upgrade slower |
| `limit` with a number outside 1 to 100 is `WRONG_USE` for an agent too, not `APPROVAL_NEEDED` | Otherwise the owner would get a command that cannot work. Nothing changes in either case |

## Open faults

1. **Serious: `uninstall --with-data` can keep the keys and say that it deleted them.** When `/var/lib/sigillum` is a link, for example because the owner moved the data to another disk, `uninstall_service` in `src/install.blood` removes only the link. The folder behind it stays, with all private keys, and the answer is `ok` with the line "Deletes /var/lib/sigillum". `tests/review_install.py`, part `removing`, shows it on Ubuntu 24.04. On the other three systems the service does not start with such a link, so the test does not reach this check there, but the code is the same. It was found 20 minutes before the deadline, too late to repair and test it. Until then, delete the folder behind the link by hand.
2. **The service does not start when its data folder is a link,** on Debian 12, Debian 13 and Ubuntu 26.04. The documents do not say so.
3. **The last repairs were not reviewed.** The closing review never started, because the Mac was short of memory for the 90 minutes that it waited.

## Blocked

- **The test with Nekyia on GitHub's machines.** It needs a workflow that fetches and builds Nekyia. The permission settings refused the commands for that, twice and without a reason, so it was not tried another way. The test passed in a container on arm64. For x86-64, the owner can allow such a workflow, or run `tests/nekyia.py` with both programs on a throwaway machine.

## Next

1. Repair open fault 1: delete what the link points to, or refuse with a clear answer when a data folder is a link. The failing test exists already. Decide then about fault 2.
2. Let an agent that did not write the code review commits 62c7540, bff5a90 and 984932d.
3. Run `tests/nekyia.py` and `tests/fresh.py` again, because the program changed since.
4. See every workflow green on the last commit, `install` too.
