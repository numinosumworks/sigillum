#!/usr/bin/env python3
"""Closing review of the last repairs, by an agent that did not write them (rules B3 and B8).

 1. Every state of the data folder that a kill in `put_state_back` can leave, and then a start, upgrade,
    rollback, install or uninstall: the keys stay.
 2. A new version destroys the data, and the upgrade is killed before it goes back. `rollback`, which
    the program advises, brings the data back or leaves the copy of it.
 3. The data folder is a disk of its own, or a link. A failed upgrade brings the data back, or leaves
    the copy of it.
 4. `uninstall --with-data` does not say that keys are deleted when they are behind a link inside
    the data folder.
 5. The lock: nobody else can hold it, a second command is refused, and a killed one leaves nothing.

Use, as root on a throwaway machine with systemd: python3 tests/review_closing.py RELEASES [PART...]
RELEASES is the folder that tools/make-test-releases.sh filled.
"""
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time

RELEASES = pathlib.Path(sys.argv[1]).absolute()
PROGRAM, DATA, LIB = "/usr/local/bin/sigillum", "/var/lib/sigillum", "/usr/local/lib/sigillum"
UNIT, BEFORE = "/etc/systemd/system/sigillum.service", DATA + "-before"
LOCK = "/run/.sigillum-change.lock"
SECRET, NAME = "planted-private-key-of-the-review", "*.home.example"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:900]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words):
    return subprocess.run([str(w) for w in words], capture_output=True, text=True, timeout=400, cwd="/")


def sigillum(*words):
    try:
        return json.loads(run(PROGRAM, *words, "--json").stdout)
    except (ValueError, OSError) as error:
        return {"broken": str(error)}


def confirmed(*words):
    preview = sigillum(*words)
    return sigillum(*words, "--confirm", preview["confirm"]) if preview.get("confirm") else preview


def release(name):
    return str(RELEASES / f"{name}.release")


def upgrade(name):
    return confirmed("upgrade", "--file", release(name))


def install():
    return run("sh", RELEASES / "install.sh", "--file", release("first"))


def wait(what, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.1)
    return False


def names():
    return sigillum("status").get("allowed", [])


def places():
    """Where a whole copy of the data is: the planted key and the settings with the allowed name."""
    found = []
    for top in (DATA, DATA + ".old", DATA + ".part", BEFORE + "/data", "/srv/moved"):
        try:
            if pathlib.Path(top, "certificates/planted.txt").read_text() == SECRET and NAME in pathlib.Path(top, "settings.json").read_text():
                found.append(top)
        except OSError:
            pass
    return found


def fresh(version="first"):
    run("systemctl", "disable", "--now", "sigillum")
    run("umount", DATA)
    run("rm", "-rf", PROGRAM, LIB, DATA, DATA + ".old", DATA + ".part", BEFORE, UNIT, UNIT + ".d", "/srv/moved", "/srv/keys")
    run("systemctl", "daemon-reload")
    run("systemctl", "reset-failed", "sigillum")
    done = install()
    if done.returncode != 0:
        raise RuntimeError(f"no fresh installation: {done}")
    planted = pathlib.Path(DATA, "certificates/planted.txt")
    planted.write_text(SECRET)
    shutil.chown(planted, "sigillum", "sigillum")
    planted.chmod(0o600)
    confirmed("allow", NAME)
    if version != "first":
        upgrade(version)
    assert places() == [DATA], places()


def states():
    old, part = DATA + ".old", DATA + ".part"

    def halves(folder):
        os.makedirs(folder + "/certificates")

    def between():
        run("cp", "-a", DATA, part)
        os.rename(DATA, old)

    def between_and_empty():
        between()
        os.mkdir(DATA, 0o700)

    def only_old():
        os.rename(DATA, old)

    makers = {"between the two moves": between, "between them, with an empty folder": between_and_empty, "with only .old": only_old,
              "with a part of .part": lambda: halves(part), "with a part of .old": lambda: halves(old)}
    ways = {"start": lambda: run("systemctl", "start", "sigillum"), "install": install, "upgrade": lambda: upgrade("second"),
            "rollback": lambda: confirmed("rollback"), "uninstall": lambda: confirmed("uninstall")}
    for state, make in makers.items():
        for way, act in ways.items():
            fresh()
            if way == "rollback":
                shutil.copy(PROGRAM, LIB + "-copy")
                os.makedirs(LIB, exist_ok=True)
                os.rename(LIB + "-copy", LIB + "/previous")
            run("systemctl", "stop", "sigillum")
            make()
            said = act()
            if way != "uninstall":
                wait(lambda: sigillum("status").get("ok"), 15)
            check(f"1: cut off {state}, then {way}: the data is there", DATA in places() and (way == "uninstall" or NAME in names()), (said, places(), names()))


def killed_after_the_damage():
    fresh("second")
    value = sigillum("upgrade", "--file", release("ends"))["confirm"]
    busy = subprocess.Popen([PROGRAM, "upgrade", "--file", release("ends"), "--confirm", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    hit = wait(lambda: not os.path.exists(DATA + "/settings.json"), 30)
    os.killpg(busy.pid, signal.SIGKILL)
    busy.wait()
    print(f"note  the new version destroyed the settings: {hit}. Whole copies: {places()}")
    check("2: right after the kill, one whole copy is left", places() == [BEFORE + "/data"], places())
    # `ends` also turns the emergency stop on, which is not what this is about.
    pathlib.Path(DATA, "paused.json").unlink(missing_ok=True)
    answer = confirmed("rollback")
    check("2: rollback brings the data back, or leaves the copy", places() != [], (answer, places(), sigillum("status")))


def other_disk():
    fresh("second")
    run("systemctl", "stop", "sigillum")
    os.rename(DATA, "/srv/moved")
    os.mkdir(DATA, 0o700)
    run("mount", "--bind", "/srv/moved", DATA)
    run("systemctl", "start", "sigillum")
    check("3: the service runs with a disk of its own as data folder", wait(lambda: NAME in names(), 15), sigillum("status"))
    answer = upgrade("ends")
    found = places()
    check("3: with a disk of its own, a failed upgrade brings the data back", DATA in found, (answer, found, names()))
    check("3: or it leaves a whole copy", found != [], (answer, found))
    confirmed("uninstall")
    check("3: also after uninstall, which promises to keep all keys and names", places() != [], places())
    run("umount", DATA)


def link():
    fresh("second")
    run("systemctl", "stop", "sigillum")
    os.rename(DATA, "/srv/moved")
    os.symlink("/srv/moved", DATA)
    run("systemctl", "start", "sigillum")
    if not wait(lambda: NAME in names(), 15):
        print("note  the service does not run with a link as data folder")
        return
    answer = upgrade("ends")
    check("3: with a link as data folder, a failed upgrade brings the data back or leaves a copy", places() != [], (answer, places(), names()))


def link_inside():
    fresh()
    run("systemctl", "stop", "sigillum")
    os.rename(DATA + "/certificates", "/srv/keys")
    os.symlink("/srv/keys", DATA + "/certificates")
    run("systemctl", "start", "sigillum")
    check("4: the service runs with a link inside the data folder", wait(lambda: NAME in names(), 15), sigillum("status"))
    answer = confirmed("uninstall", "--with-data")
    check("4: uninstall --with-data does not say that keys are deleted that are not", not os.path.exists("/srv/keys/planted.txt") or not answer.get("ok"), answer)


def lock():
    fresh()
    state = os.stat(LOCK)
    check("5: only root can open the lock", state.st_uid == 0 and state.st_mode & 0o077 == 0, oct(state.st_mode))
    value = sigillum("upgrade", "--file", release("silent"))["confirm"]
    busy = subprocess.Popen([PROGRAM, "upgrade", "--file", release("silent"), "--confirm", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    wait(lambda: os.path.exists(LIB + "/previous.old"))
    time.sleep(2)
    for words in (("install",), ("rollback",), ("uninstall",), ("upgrade", "--file", release("second"))):
        answer = sigillum(*words)
        check(f"5: {words[0]} is refused during an upgrade", answer.get("code") == "CHANGE_RUNNING", answer)
    os.killpg(busy.pid, signal.SIGKILL)
    busy.wait()
    answer = confirmed("rollback")
    check("5: after a kill, the lock is free and rollback works", answer.get("changed") and places() == [DATA] and NAME in names(), answer)


for part in (killed_after_the_damage, other_disk, link, link_inside, lock, states):
    if len(sys.argv) < 3 or part.__name__ in sys.argv[2:]:
        print(f"-- {part.__name__}", flush=True)
        try:
            part()
        except Exception as error:
            check(f"{part.__name__} runs to its end", False, repr(error))
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
