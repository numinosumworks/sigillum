# Progress of the first version

- **Started:** 2026-12-29 15:19 CET
- **Deadline:** 2026-12-30 00:19 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | done. A second agent reviewed steps 0 and 1: no serious fault, 7 small ones, repaired |
| 2 | The conversation with Let's Encrypt | built, tested and reviewed: 2 serious and 4 small faults in steps 2 and 3, repaired. The closing review read the repair and found no fault in it |
| 3 | DNS at Cloudflare | built. The test found a real fault on GitHub: records were forgotten when Cloudflare listed them with a wrong id. Repaired. Reviewed together with step 2 |
| 4 | Storing, handing over and renewing | built, tested and reviewed: 7 serious and 8 small faults in steps 4 and 5, repaired. The closing review found one serious fault in the repair, also repaired. [Decision 0006](../adr/0006-repair-damaged-files-during-the-emergency-stop.md) is proposed |
| 5 | Agent interface | built, tested and reviewed together with step 4 |
| 6 | Install, upgrade, rollback, uninstall | built, tested and reviewed: 3 serious and 8 small faults, repaired. The closing review found three more serious ones, the review after it one, and the next one five in how upgrades use the copy of the data. All are repaired. **No new agent has looked at the last repair** |
| 7 | Skills, documents, Nekyia, the fresh agent and the full list | documents and skills are written. The tests with Nekyia and the fresh agent passed before the last two repairs of the program, and were not repeated. Reviewed together with step 6 |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

- **GitHub** means x86-64 and arm64, on commit 984932d, unless a line names another one. The runs of the newest commit are in pull request 6.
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
| [x] | Install, upgrade, a broken upgrade and uninstall work on a clean machine | `tests/install.py`, `tests/review_install.py`, `tests/review_closing.py`, `tests/review_last.py` and `tests/review_end.py`, see `.github/workflows/install.yml` | GitHub: the first four passed on d8bc543, with Blood 0.0.28, on all four systems and both processors. Container: all five passed on Ubuntu 26.04 and Debian 13, with the last repair |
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
| Blood 0.0.28 instead of 0.0.26 | The owner approved this on 2026-12-30. Two lines in `src/agents.blood` changed, and the two grants in `package.blood` name their source. The assignment asks for the version that Tinctura uses, so Tinctura has to follow. `docs/proof.md` keeps the version that it ran with |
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
| The data folder must be a plain folder, not a link and not a disk of its own | Otherwise Sigillum could not put the data back after a failed upgrade, or could say that keys are deleted that are not. It refuses and changes nothing. This can be allowed later |
| `limit` with a number outside 1 to 100 is `WRONG_USE` for an agent too, not `APPROVAL_NEEDED` | Otherwise the owner would get a command that cannot work. Nothing changes in either case |

## The closing review

On 2026-12-30, an agent that did not write the code read the repairs of 62c7540, bff5a90, 984932d and be44b9c. It proved the last of these faults by a run and found the others by reading. Its tests are `src/review_closing_tests.blood` and `tests/review_closing.py`.

| Serious fault | Repair |
|---|---|
| After an upgrade that was cut off, the next `rollback` deleted the only good copy of the data | That copy stays, and is used until a version is healthy with the data |
| When putting the data back failed, the good copy was deleted too | It stays, also after `uninstall` without `--with-data`. Upgrade and rollback refuse a data folder that is a link, has a link inside or is a disk of its own |
| `uninstall --with-data` did not see a link inside the data folder, and said that the keys behind it were deleted | It looks through its folders completely, and refuses when there is a link |
| After `undo`, two certificates could have the same folder | The one that comes back gets a new folder |

The test for the last one also expected the old number of the folder. That line is gone, because the repair changes the number on purpose. The check that the two numbers differ is the same.

## The review after it

On 2026-12-30, another new agent reviewed be44b9c, 6cb0def and 901e634. Its tests are `src/review_last_tests.blood` and `tests/review_last.py`.

- **Serious, proven by runs:** after an upgrade that was cut off, the copy of the old data was trusted at any age. A later `rollback` or upgrade could bring back a name that the owner had removed, and replace newer keys. Now the copy is only put back when files are missing or cannot be read. Otherwise the data that is there counts. When the copy knows something more, it goes to `/var/lib/sigillum-older`, and the answer says so.
- **Rare, with the same effect:** a copy that was half deleted looked whole. It now gets another name before it is deleted.
- **Small, repaired:** a new program is written to the disk before it is moved into place, and `uninstall --with-data` looks for links in the folders of a cut-off upgrade too.
- **No fault:** 300 random orders of request, stop, undo and restore never gave two certificates in use the same folder.

## The review of the copy

On 2026-12-30, another new agent reviewed e3e66bf and d8bc543. Its tests are `src/review_end_tests.blood` and `tests/review_end.py`. It found no fault in the change to Blood 0.0.28 and in the changed disk test. In the way that upgrades use the copy of the data, it proved five serious faults by runs:

1. When the service was stopped before an upgrade, and the new version destroyed the settings, the only good copy was deleted.
2. After an upgrade that was cut off, one damaged certificate was enough to put the whole old copy over newer names and keys.
3. When the service was stopped before the upgrade that was cut off, a later `rollback` could delete the only good settings.
4. The only good key of a certificate that is not renewed any more could be deleted without a word.
5. A second copy that was set apart replaced the first one.

All had one cause: the answer of the service decided whether the copy was needed, and the copy came back completely or not at all. Now there are two rules. Of an old copy, only the files come back that are damaged now, one by one. And a copy is deleted only when the data folder still has every certificate, account, key, revocation and setting in it, byte for byte. Otherwise it goes to a folder with a number in `/var/lib/sigillum-older`, and the answer says so, also when the change failed.

The price: a copy with private keys can stay on the server until the owner deletes it. `uninstall --with-data` deletes it too. In `tests/review_last.py`, two lines changed, because the copy has a number now and no `status.json`.

## Open faults

1. **The last repair was not reviewed by a new agent.**
2. Small: `uninstall` deletes the file of its lock while it still holds the lock, so for a very short time another command could start.
3. Small: after a crash at one exact moment, a renewal can come about a day late.
4. Small: a service that was taken over can put a link in its data folder, and so block upgrades. Stopping the service and deleting the link helps.
5. Small: `uninstall --with-data` can refuse when the service deletes a file at that moment. Running it again helps.
6. **Not explained:** on 2026-12-30, `review_server.py full_disk` failed once in a container while it was set up, because the DNS key was refused. 460 repeats of that step did not show it again, 400 of them on a busy machine. The test now prints the reason.

## Blocked

- **The test with Nekyia on GitHub's machines.** It needs a workflow that fetches and builds Nekyia. The permission settings refused the commands for that, twice and without a reason, so it was not tried another way. The test passed in a container on arm64. For x86-64, the owner can allow such a workflow, or run `tests/nekyia.py` with both programs on a throwaway machine.

## Next

1. See every workflow green on the newest commit.
2. Let an agent that did not write the code review the last repair, in `src/install.blood`.
3. Run `tests/nekyia.py` and `tests/fresh.py` again, because the program changed since.
