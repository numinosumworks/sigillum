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

Use, as root on a throwaway machine with systemd: python3 tests/review_install.py RELEASES [PART...]

RELEASES has install.sh, first (0.1.0), second (0.2.0), silent and ends (0.3.0) as
tools/make-test-releases.sh makes them, and brief (0.3.0): it answers well and ends after four
seconds. For brief, change `Signals.wait(signals, .None)` in src/serve.blood to `.Some(4_000_000_000)`.
"""
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time

RELEASES = pathlib.Path(sys.argv[1]).absolute()
PROGRAM, DATA, LIB = "/usr/local/bin/sigillum", "/var/lib/sigillum", "/usr/local/lib/sigillum"
UNIT = "/etc/systemd/system/sigillum.service"
OLD = DATA + ".old"
SECRET = "planted-private-key-of-the-review"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:900]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words, user=None):
    line = (["runuser", "-u", user, "--"] if user else []) + [str(w) for w in words]
    return subprocess.run(line, capture_output=True, text=True, timeout=400, cwd="/")


def sigillum(*words, user=None):
    try:
        done = run(PROGRAM, *words, "--json", user=user)
        return json.loads(done.stdout)
    except (ValueError, OSError) as error:
        return {"broken": str(error)}


def confirmed(*words):
    preview = sigillum(*words)
    return sigillum(*words, "--confirm", preview["confirm"]) if preview.get("confirm") else preview


def release(name):
    return str(RELEASES / f"{name}.release")


def install(name="first", file=None):
    return run("sh", RELEASES / "install.sh", "--file", file or release(name))


def upgrade(name):
    return confirmed("upgrade", "--file", release(name))


def wait(what, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.2)
    return False


def version():
    return sigillum("status").get("version")


def active():
    return run("systemctl", "is-active", "sigillum").stdout.strip()


def planted(folder=DATA):
    return pathlib.Path(folder, "certificates", "planted.txt")


def has_data():
    return planted().exists() and planted().read_text() == SECRET and "*.home.example" in sigillum("status").get("allowed", [])


def fresh():
    """The first version, with a file that stands for the stored keys, and a name that is allowed."""
    run("systemctl", "disable", "--now", "sigillum")
    run("rm", "-rf", PROGRAM, LIB, DATA, OLD, DATA + ".part", DATA + "-before", UNIT, UNIT + ".d")
    run("systemctl", "daemon-reload")
    run("systemctl", "reset-failed", "sigillum")
    done = install()
    if done.returncode != 0:
        raise RuntimeError(f"no fresh installation: {done}")
    planted().write_text(SECRET)
    shutil.chown(planted(), "sigillum", "sigillum")
    planted().chmod(0o600)
    confirmed("allow", "*.home.example")
    assert has_data()


def start(name):
    value = sigillum("upgrade", "--file", release(name))["confirm"]
    return lambda: subprocess.Popen([PROGRAM, "upgrade", "--file", release(name), "--confirm", value, "--json"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)


def readable_for_others():
    """Files with the planted secret that a user without rights can read."""
    return run("grep", "-rlsF", SECRET, "/usr/local", "/var/lib", "/var/log", "/etc", "/run", user="stranger").stdout.split()


def bad_releases():
    good = pathlib.Path(release("first")).read_bytes()
    at = good.index(b"\nsignature ") + 1
    end = good.index(b"\n", at) + 1
    work = pathlib.Path("/root/r")
    work.mkdir(exist_ok=True)
    (work / "text").write_bytes(good[:at])
    run("openssl", "genpkey", "-algorithm", "ed25519", "-out", work / "key")
    run("openssl", "pkeyutl", "-sign", "-inkey", work / "key", "-rawin", "-in", work / "text", "-out", work / "sig")
    other = b"signature " + run("openssl", "base64", "-A", "-in", work / "sig").stdout.encode() + b"\n"
    here, there = (b"arm64", b"x86_64") if b"processor arm64\n" in good[:at] else (b"x86_64", b"arm64")
    return {"with one changed byte": good[:-50] + bytes([good[-50] ^ 1]) + good[-49:], "signed with another key": good[:at] + other + good[end:], "with one byte more": good + b"x",
            "that says another processor": good.replace(b"processor " + here, b"processor " + there, 1), "with a script as program": good[:end] + b"#!/bin/sh\ntouch /root/r/ran\n"}


def refusals():
    bad = pathlib.Path("/root/r/bad")
    for what, data in bad_releases().items():
        bad.write_bytes(data)
        done = install(file=bad)
        check(f"1, 2: install.sh refuses a release {what}", done.returncode != 0 and not os.path.exists(PROGRAM) and not os.path.exists(DATA) and not os.path.exists("/root/r/ran"), done)
    check("1: nothing is left in /usr/local/lib", not [n for n in os.listdir("/usr/local/lib") if "sigillum" in n], os.listdir("/usr/local/lib"))
    fresh()
    for what, data in bad_releases().items():
        bad.write_bytes(data)
        answer = confirmed("upgrade", "--file", str(bad))
        check(f"1, 2: upgrade refuses a release {what}", answer.get("code") == "RELEASE_INVALID" and version() == "0.1.0" and not os.path.exists("/root/r/ran"), answer)
    shutil.copy(release("second"), "/root/r/a name; touch x")
    answer = confirmed("upgrade", "--file", "/root/r/a name; touch x")
    check("2: the name of the file does not matter", answer.get("changed") and version() == "0.2.0" and has_data(), answer)
    answer = upgrade("first")
    check("8: an older release is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)


def broken_installations():
    fresh()
    os.remove(UNIT)
    run("systemctl", "daemon-reload")
    done = install()
    check("3: without its unit, an installation is repaired and keeps the data", done.returncode == 0 and wait(lambda: active() == "active") and has_data(), done)
    run("systemctl", "disable", "--now", "sigillum")
    done = install()
    check("3: an installation that was cut off before the start is finished, or the answer says that it does not run", active() == "active" or done.returncode != 0, (done.stdout, active()))
    run("systemctl", "enable", "--now", "sigillum")
    os.remove(PROGRAM)
    pathlib.Path(PROGRAM).write_bytes(b"broken")
    os.chmod(PROGRAM, 0o755)
    done = install()
    check("3: a broken program is replaced, or the owner gets a step that works", run(PROGRAM, "version").returncode == 0 if "sudo sigillum" not in done.stdout + done.stderr else False, done)


def killed():
    for moment in (0.03, 0.06, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 1.0):
        fresh()
        busy = start("second")()
        time.sleep(moment)
        ended = busy.poll() is not None
        if not ended:
            os.killpg(busy.pid, signal.SIGKILL)
        busy.wait()
        time.sleep(1)
        where = (ended, version(), active(), sorted(os.listdir(LIB)) if os.path.exists(LIB) else [])
        check(f"14: killed after {moment} s, nobody else can read a key", readable_for_others() == [], readable_for_others())
        answer = upgrade("second")
        check(f"5: killed after {moment} s {where}, the same command again ends well", answer.get("ok") and wait(lambda: version() == "0.2.0", 10) and has_data(), (answer, version()))


def cut_off_while_the_data_goes_back():
    """`put_state_back` moves DATA to DATA.old, and then the copy to DATA. This is the disk when it is
    killed, or the power fails, between the two."""
    fresh()
    run("systemctl", "stop", "sigillum")
    os.rename(DATA, OLD)
    run("systemctl", "start", "sigillum")
    wait(lambda: sigillum("status").get("ok"))
    check("5: cut off while the data goes back, the data comes back or a fault says where it is", has_data() or OLD in json.dumps(sigillum("status")), sigillum("status"))
    preview = sigillum("uninstall")
    confirmed("uninstall")
    check("5, 11: and `uninstall`, which promises to keep all keys, keeps them", planted().exists() or planted(OLD).exists(), preview.get("effects"))


def killed_while_the_data_goes_back():
    """The same without a pretended disk: the upgrade to `ends`, which destroys the settings, is killed
    at the moment when the data folder is not there. It then does what the program itself advises."""
    for attempt in range(6):
        fresh()
        upgrade("second")
        busy = start("ends")()
        while busy.poll() is None and not (os.path.exists(OLD) and not os.path.exists(DATA)):
            pass
        if busy.poll() is None:
            os.killpg(busy.pid, signal.SIGKILL)
        busy.wait()
        time.sleep(0.5)
        if not os.path.exists(DATA):
            break
    else:
        print("note  the moment was not hit in 6 attempts")
        return
    print(f"note  hit in attempt {attempt + 1}: {sorted(n for n in os.listdir('/var/lib') if 'sigillum' in n)}")
    said = sigillum("status")
    run("systemctl", "restart", "sigillum")
    wait(lambda: sigillum("status").get("ok"), 10)
    check("5: killed while the data goes back, a restart as `status` advises finds the data or a fault", has_data() or sigillum("status").get("faults"), (said, sigillum("status")))
    confirmed("uninstall")
    check("5, 11: and `uninstall` keeps the keys", planted().exists() or planted(OLD).exists(), [n for n in os.listdir("/var/lib") if "sigillum" in n])


def rollback_during_an_upgrade():
    """The new version never answers, and the owner does not wait but runs `rollback` elsewhere."""
    fresh()
    busy = start("silent")()
    time.sleep(5)
    answer = confirmed("rollback")
    good = version()
    said = busy.communicate(timeout=300)[0]
    time.sleep(3)
    check("9: rollback while an upgrade waits, and the version before keeps running", version() == "0.1.0" and active() == "active", (answer, good, said, active()))


def versions_that_end():
    fresh()
    upgrade("second")
    began = time.time()
    answer = upgrade("silent")
    check("7: a version that never answers is not kept", answer.get("code") == "UPGRADE_FAILED" and version() == "0.2.0" and has_data() and time.time() - began < 180, answer)
    answer = upgrade("brief")
    time.sleep(30)
    check("6: a version that answers once and then ends is not kept", version() == "0.2.0" and active() == "active", (answer, active(), sigillum("status")))
    if version() != "0.2.0":
        answer = confirmed("rollback")
        check("6: rollback by hand then helps", version() == "0.2.0" and has_data(), answer)


def at_once():
    fresh()
    upgrade("second")
    begin = start("silent")
    first = begin()
    time.sleep(3)
    second = begin()
    out = [p.communicate(timeout=300)[0] for p in (first, second)]
    time.sleep(2)
    check("9: two upgrades to a bad version at once end with the version before", version() == "0.2.0" and active() == "active" and has_data(), (out, active(), version(), run(PROGRAM, "version").stdout, os.listdir(LIB)))
    fresh()
    value = sigillum("uninstall")["confirm"]
    busy = start("second")()
    time.sleep(0.3)
    gone = run(PROGRAM, "uninstall", "--confirm", value, "--json")
    said = busy.communicate(timeout=300)[0]
    whole = os.path.exists(PROGRAM) == os.path.exists(UNIT) and (active() == "active") == os.path.exists(PROGRAM)
    check("9: an uninstall during an upgrade leaves one whole state", whole, (gone.stdout, said, os.path.exists(PROGRAM), os.path.exists(UNIT), active()))
    check("9: and the data is still there", planted().exists())


def going_back():
    fresh()
    upgrade("second")
    confirmed("allow", "later.example")
    answer = confirmed("rollback")
    check("10: a name that came after the upgrade is there after rollback", version() == "0.1.0" and "later.example" in sigillum("status").get("allowed", []), answer)
    confirmed("rollback")
    check("10: a second rollback leaves a program that runs", active() == "active" and version() == "0.2.0")


def removing():
    fresh()
    other = pathlib.Path("/usr/local/lib/other-program")
    other.write_text("x")
    confirmed("uninstall")
    check("11: a file of another program stays", other.exists())
    check("11: the data stays", planted().exists())
    run("useradd", "--system", "newcomer")
    check("12: the kept keys are closed, also for a new user", run("cat", planted(), user="newcomer").returncode != 0 and run("ls", DATA, user="newcomer").returncode != 0)
    run("userdel", "newcomer")
    # The owner moved the data to another disk, with a link.
    fresh()
    run("systemctl", "stop", "sigillum")
    run("rm", "-rf", "/srv/moved")
    run("mv", DATA, "/srv/moved")
    os.symlink("/srv/moved", DATA)
    run("systemctl", "start", "sigillum")
    if wait(lambda: sigillum("status").get("ok"), 15):
        answer = confirmed("uninstall", "--with-data")
        check("4, 11: with a link as data folder, `--with-data` deletes the keys or says that it did not", not planted("/srv/moved").exists() or not answer.get("ok"), answer)
    else:
        print("note  the service does not run with a link as data folder:", active())


def without_rights():
    fresh()
    before = [os.stat(p).st_mtime_ns for p in (PROGRAM, UNIT)]
    for words in (("install",), ("upgrade", "--file", release("second")), ("rollback",), ("uninstall",), ("uninstall", "--with-data")):
        for more in ((), ("--confirm", "0" * 16)):
            answer = sigillum(*words, *([] if words[0] == "install" else more), user="stranger")
            check(f"13: a user cannot run {words[0]} {words[-1] if len(words) == 2 else ''}{' with a value' if more else ''}", answer.get("code") == "APPROVAL_NEEDED" and "--confirm" not in json.dumps(answer), answer)
    check("13: nothing changed", before == [os.stat(p).st_mtime_ns for p in (PROGRAM, UNIT)] and version() == "0.1.0")
    check("14: nobody else can read a key", readable_for_others() == [], readable_for_others())


def exchanged():
    """The preview is for one file, and another one is there when it is confirmed."""
    fresh()
    place = "/root/new.release"
    shutil.copy(release("second"), place)
    value = sigillum("upgrade", "--file", place)["confirm"]
    shutil.copy(release("silent"), place)
    answer = sigillum("upgrade", "--file", place, "--confirm", value)
    check("15: a release that was exchanged after the preview is refused", answer.get("code") == "PREVIEW_OUTDATED" and version() == "0.1.0", answer)


def documents():
    root = pathlib.Path(__file__).parent.parent
    text = "".join((root / p).read_text() for p in ("README.md", "docs/first-certificate.md", "skills/sigillum-operator/SKILL.md", "skills/sigillum-developer/SKILL.md"))
    # Only what stands as a command: after a backtick, `sudo` or at the start of a line.
    names = sorted(set(re.findall(r"(?:`|sudo |^)sigillum ([a-z][a-z-]+)", text, re.M)) - {"mcp"})
    unknown = [n for n in names if sigillum(n, "--no-such-option", user="stranger").get("code") != "WRONG_USE"]
    check(f"16: the program knows all {len(names)} commands in the documents", names and unknown == [], unknown)


run("useradd", "--create-home", "stranger")
for part in (refusals, broken_installations, killed, cut_off_while_the_data_goes_back, killed_while_the_data_goes_back, versions_that_end, at_once, rollback_during_an_upgrade, going_back, removing, without_rights, exchanged, documents):
    if len(sys.argv) < 3 or part.__name__ in sys.argv[2:]:
        print(f"-- {part.__name__}", flush=True)
        try:
            part()
        except Exception as error:
            check(f"{part.__name__} runs to its end", False, repr(error))
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
