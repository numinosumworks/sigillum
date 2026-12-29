#!/usr/bin/env python3
"""Review of steps 6 and 7 by a second agent (rules B3 and B8).

This list was written from docs/design.md, docs/adr/ and docs/plans/ alone,
before anything in src/ or tests/ was opened. The code below it came later.

Installing
 1. A release file with one changed byte is refused, and nothing on the machine changes.
 2. A good release under another name, for the other processor, or signed with
    another key is refused before anything in it runs.
 3. Installing over an older or a broken installation keeps the names,
    certificates and keys, or refuses and changes nothing.
 4. A folder of Sigillum that is already a link to somewhere else is not
    followed: the place it points to keeps its owner, rights and content.
Upgrading
 5. The upgrade is killed with SIGKILL at many different moments. Afterwards the
    service runs, or one repeated command makes it run, with the same data.
 6. A new version that starts, answers once and then ends is not kept.
 7. A new version that never answers is not kept, within a bounded time.
 8. An older release is refused by `upgrade`, also with a correct signature.
 9. Two upgrades, or an upgrade and an uninstall, at once: one is refused or
    waits, and one whole version is left.
Going back
10. A certificate or an allowed name that came after the upgrade is still there
    after `rollback`. A second `rollback` does not leave a machine without a program.
Removing
11. `uninstall` leaves a file of another program in the same folder, and the
    files that programs got. `uninstall --with-data` does not follow a link out
    of the folder of Sigillum.
12. After `uninstall`, the kept keys are not readable for another user, also not
    for a new user that gets the freed user number.
Rights
13. A user without rights who runs install, upgrade, rollback or uninstall gets
    a refusal with the command for the owner, and nothing changes.
14. No key, account key or DNS key is readable for others in any folder, copy or
    log that an install, upgrade or rollback leaves behind.
15. The file that is installed is the file that was checked: a user who can write
    to the folder of the release cannot exchange it in between.
Documents
16. Each command in the README, docs/first-certificate.md and both skills exists
    in the program, with those options.
"""
