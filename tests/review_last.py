#!/usr/bin/env python3
"""Review of commit 6cb0def, by an agent that did not write it (rules B3 and B8).

An upgrade is killed after the new version is healthy, so /var/lib/sigillum-before stays. The owner then
uses the server, takes back a name, allows another one, and a newer key arrives. No later command may
put the old copy over that.

 1. after_cut_rollback, after_cut_upgrade: the next change is `rollback`, or the same `upgrade` again.
 2. after_reinstall: `uninstall`, install again, use it, and then a normal upgrade.
 3. only_added: the same as 1, but nothing was taken back.
 4. half_copy: the copy itself is only half there, as after a power cut while it was deleted.

Use, as root on a throwaway machine with systemd: python3 tests/review_last.py RELEASES [PART...]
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
OLD, NEW = "*.home.example", "*.new.example"
KEY = pathlib.Path(DATA, "certificates/planted.txt")
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1100]}"), flush=True)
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


def upgrade(name):
    return confirmed("upgrade", "--file", RELEASES / f"{name}.release")


def install():
    done = run("sh", RELEASES / "install.sh", "--file", RELEASES / "first.release")
    if done.returncode != 0:
        raise RuntimeError(f"no installation: {done}")


def wait(what, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.1)
    return False


def plant(text):
    KEY.write_text(text)
    shutil.chown(KEY, "sigillum", "sigillum")
    KEY.chmod(0o600)


def state():
    s = sigillum("status")
    return {"version": s.get("version"), "allowed": s.get("allowed"), "key": KEY.read_text() if KEY.exists() else None}


def cut_upgrade():
    """Version 0.1.0 with one name and one key, and an upgrade to 0.2.0 that is killed when that one is healthy."""
    run("systemctl", "disable", "--now", "sigillum")
    run("rm", "-rf", PROGRAM, LIB, DATA, DATA + ".old", DATA + ".part", BEFORE, UNIT, UNIT + ".d")
    run("systemctl", "daemon-reload")
    run("systemctl", "reset-failed", "sigillum")
    install()
    plant("old key")
    confirmed("allow", OLD)
    file = str(RELEASES / "second.release")
    value = sigillum("upgrade", "--file", file)["confirm"]
    busy = subprocess.Popen([PROGRAM, "upgrade", "--file", file, "--confirm", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    assert wait(lambda: sigillum("status").get("version") == "0.2.0"), "0.2.0 never answered"
    os.killpg(busy.pid, signal.SIGKILL)
    busy.wait()
    assert os.path.isdir(BEFORE + "/data") and os.path.exists(LIB + "/previous.old"), "the cut left something else"
    assert state() == {"version": "0.2.0", "allowed": [OLD], "key": "old key"}, state()


def use(take_back=True):
    assert confirmed("allow", NEW).get("changed")
    if take_back:
        assert confirmed("disallow", OLD).get("changed")
    plant("newer key")


def judge(way, answer, names):
    after = state()
    check(f"{way}: the names stay as the owner left them", after["allowed"] == names, (answer, after))
    check(f"{way}: the newer key stays", after["key"] == "newer key", (answer, after))


def after_cut_rollback():
    cut_upgrade()
    use()
    answer = confirmed("rollback")
    judge("1: rollback", answer, [NEW])
    # Added by the author with the repair: the old copy is not lost, and the owner learns where it is.
    older = pathlib.Path(DATA + "-older")
    check("1: the old copy is set apart for root only, and the answer names it", (older / "1/data/certificates/planted.txt").read_text() == "old key" and older.stat().st_mode & 0o077 == 0 and str(older) in str(answer.get("warnings")), answer)


def after_cut_upgrade():
    cut_upgrade()
    use()
    judge("1: upgrade", upgrade("second"), [NEW])


def after_reinstall():
    cut_upgrade()
    answer = confirmed("uninstall")
    assert answer.get("changed"), answer
    print(f"note  the copy is there after uninstall: {os.path.exists(BEFORE + '/data')}, named in the answer: {BEFORE in json.dumps(answer)}")
    install()
    use()
    judge("2: install again, upgrade", upgrade("second"), [NEW])


def only_added():
    cut_upgrade()
    use(take_back=False)
    judge("3: rollback", confirmed("rollback"), [OLD, NEW])


def half_copy():
    cut_upgrade()
    use(take_back=False)
    # `rm` was cut off in the copy. This state is made by hand.
    os.remove(BEFORE + "/data/certificates/planted.txt")
    pathlib.Path(BEFORE, "status.json").unlink(missing_ok=True)  # Versions since then do not write it.
    judge("4: a new version that destroys the settings", upgrade("ends"), [OLD, NEW])


for part in (after_cut_rollback, after_cut_upgrade, after_reinstall, only_added, half_copy):
    if len(sys.argv) < 3 or part.__name__ in sys.argv[2:]:
        print(f"-- {part.__name__}", flush=True)
        try:
            part()
        except Exception as error:
            check(f"{part.__name__} runs to its end", False, repr(error))
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
