#!/usr/bin/env python3
"""Review of commits e3e66bf and d8bc543, by an agent that did not write them (rules B3 and B8).

The start is that of tests/review_last.py: an upgrade to 0.2.0 is killed after 0.2.0 is healthy, so
/var/lib/sigillum-before stays. The damage is made by hand.

 1. one_damaged: the owner changes names and a newer key arrives. Then one stored certificate is damaged.
    `rollback` may not take the names and the newer key away.
 2. healthy_damaged: one stored certificate is damaged and nothing else changed. The copy has the only good
    key of it. It may not be deleted without a word.
 3. settings_gone, settings_half: the service did not run when the first upgrade began, so the copy has no
    status.json. Then the settings are damaged. The copy may not be deleted without a word.
 4. second_older: a copy is in /var/lib/sigillum-older already when a second one comes.
 5. preview: `uninstall`, with and without `--with-data`, does what its preview says with every folder.
 6. running, stopped: nothing is cut off. A new version destroys the settings and ends, so the version before
    comes back. The names must come back too, also when the service did not run before the upgrade.

Use, as root on a throwaway machine with systemd: python3 tests/review_end.py RELEASES [PART...]
"""
import hashlib
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys

here = pathlib.Path(__file__).with_name("review_last.py").read_text()
exec(here[:here.index("\nfor part in (")])  # Its helpers, without its tests.

OLDER = DATA + "-older"
CERTIFICATE = pathlib.Path(DATA, "certificates/photos.home.example.json")
SETTINGS = pathlib.Path(DATA, "settings.json")
plant_key = plant


def plant_certificate():
    s = {"chain": "chain", "key": "the only good key", "names": ["photos.home.example"], "not_before": 0, "not_after": 4000000000, "got": 0, "real": False, "directory": "x", "number": 1, "sum": ""}
    s["sum"] = hashlib.sha256(json.dumps(s, separators=(",", ":")).encode()).hexdigest()
    CERTIFICATE.write_text(json.dumps(s, separators=(",", ":")))
    shutil.chown(CERTIFICATE, "sigillum", "sigillum")
    CERTIFICATE.chmod(0o600)


def plant(text):
    plant_key(text)
    if text == "old key":
        plant_certificate()


def certificate_state():
    return [c["state"] for c in sigillum("certificates").get("certificates", [])]


def cut(name):
    """An upgrade that is killed when the new version answers."""
    file = str(RELEASES / f"{name}.release")
    value = sigillum("upgrade", "--file", file)["confirm"]
    busy = subprocess.Popen([PROGRAM, "upgrade", "--file", file, "--confirm", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    assert wait(lambda: sigillum("status").get("version") == "0.2.0"), "0.2.0 never answered"
    os.killpg(busy.pid, signal.SIGKILL)
    busy.wait()
    assert os.path.isdir(BEFORE + "/data"), "no copy after the cut"


def holds(text):
    """The folders of Sigillum in which a file has this text."""
    return [d for d in (DATA, DATA + ".part", DATA + ".old", BEFORE, BEFORE + ".gone", OLDER) if os.path.isdir(d) and run("grep", "-rqF", text, d).returncode == 0]


def has_good_settings():
    """The folders whose settings still allow the old name. The change log names it too, and does not count."""
    files = [pathlib.Path(d, "settings.json") for d in (DATA, BEFORE + "/data", BEFORE + ".gone/data", OLDER + "/data")]
    return [str(f) for f in files if f.exists() and OLD in f.read_text()]


def says(answer):
    return BEFORE in json.dumps(answer) or OLDER in json.dumps(answer)


def one_damaged():
    cut_upgrade()
    assert "damaged" not in certificate_state(), certificate_state()
    use()
    CERTIFICATE.write_text("half")
    answer = confirmed("rollback")
    judge("1: rollback with one damaged certificate", answer, [NEW])
    check("1: the newer key is somewhere, or the answer says that data was replaced", holds("newer key") or says(answer), (answer, holds("newer key")))


def healthy_damaged():
    cut_upgrade()
    CERTIFICATE.write_text("half")
    answer = upgrade("second")
    check("2: the only good key is somewhere, or the answer says it", holds("the only good key") or says(answer), (answer, certificate_state()))


def no_answer_saved(damage, way):
    run("rm", "-rf", OLDER)
    cut_upgrade()
    # The same again, from a service that does not run.
    assert confirmed("rollback").get("changed")
    run("systemctl", "stop", "sigillum")
    cut("second")
    assert not os.path.exists(BEFORE + "/status.json"), "there is an answer from before"
    damage()
    answer = confirmed("rollback")
    check(f"3: {way}: good settings are somewhere, or the answer says it", has_good_settings() or says(answer), (answer, state(), has_good_settings()))
    check(f"3: {way}: the owner still has the allowed name", state()["allowed"] == [OLD], (answer, state()))


def settings_gone():
    no_answer_saved(SETTINGS.unlink, "the settings are gone")


def settings_half():
    no_answer_saved(lambda: SETTINGS.write_text("half"), "the settings are half there")


def second_older():
    run("rm", "-rf", OLDER)
    cut_upgrade()
    use()
    first = confirmed("rollback")
    assert holds("old key") == [OLDER], (first, holds("old key"))
    cut("second")
    assert confirmed("allow", OLD).get("changed") and confirmed("disallow", NEW).get("changed")
    preview = sigillum("rollback")
    answer = sigillum("rollback", "--confirm", preview["confirm"])
    check("4: the first copy is still there, or an answer says that it went", holds("old key") or "delete" in json.dumps(preview["effects"]).lower(), (preview, answer, holds("old key")))


def broken_upgrade(runs):
    """Nothing is cut off here. The version `ends` destroys the settings and ends, so 0.1.0 comes back."""
    run("rm", "-rf", OLDER)
    cut_upgrade()
    assert confirmed("rollback").get("changed") and state()["allowed"] == [OLD] and not os.path.exists(BEFORE), state()
    if not runs:
        run("systemctl", "stop", "sigillum")
    answer = upgrade("ends")
    check(f"6: the service {'ran' if runs else 'did not run'} before: the allowed name is back, or the answer says it", state()["allowed"] == [OLD] or says(answer), (answer, state(), has_good_settings()))


def running():
    broken_upgrade(True)


def stopped():
    broken_upgrade(False)


def preview():
    run("rm", "-rf", OLDER)
    cut_upgrade()
    extra = (DATA + ".part", DATA + ".old", BEFORE + ".gone", OLDER)
    for folder in extra:
        os.makedirs(folder, exist_ok=True)
        pathlib.Path(folder, "key").write_text("a key")
    for words in (("uninstall",), ("uninstall", "--with-data")):
        shown = sigillum(*words) if os.path.exists(PROGRAM) else json.loads(run("/spare", *words, "--json").stdout)
        if words == ("uninstall",):
            shutil.copy(PROGRAM, "/spare")
        before = {d for d in (DATA, BEFORE, *extra) if os.path.exists(d)}
        answer = json.loads(run("/spare", *words, "--confirm", shown["confirm"], "--json").stdout)
        after = {d for d in before if os.path.exists(d)}
        text = json.dumps(shown["effects"])
        print(f"note  {' '.join(words)}: went {sorted(before - after)}, stayed {sorted(after)}, preview {shown['effects']['lines']}")
        check(f"5: {' '.join(words)}: works", answer.get("changed"), answer)
        check(f"5: {' '.join(words)}: every folder with keys that stays is named", all(f"{d}," in text or f"{d} " in text for d in after), after)
        if "--with-data" in words:
            check("5: no folder with keys is left", not after, after)


for part in (one_damaged, healthy_damaged, settings_gone, settings_half, second_older, running, stopped, preview):
    if len(sys.argv) < 3 or part.__name__ in sys.argv[2:]:
        print(f"-- {part.__name__}", flush=True)
        try:
            part()
        except Exception as error:
            check(f"{part.__name__} runs to its end", False, repr(error))
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
