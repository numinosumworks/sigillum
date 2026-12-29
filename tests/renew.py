#!/usr/bin/env python3
"""Storing, handing over and renewing (step 4), with a running Sigillum, as root.

Use: python3 tests/renew.py PROGRAM PEBBLE_FOLDER [TEST...]

The clock of the machine is never touched. The file for test servers moves the clock of Sigillum.
"""
import calendar
import grp
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

from server import Reader, Server, wait
from world import Answer, World

program, pebble = os.path.abspath(sys.argv[1]), sys.argv[2]
DAY = 86400
NAME = "photos.home.example"
GROUP = "sigillum-test-keys"


def offline(when, method, url):
    raise Answer(503, b"no internet")


def no_advice(method, url, status, headers, body):
    return (404, {}, b"") if "renewal" in url.lower() else (status, headers, body)


def prepare(world, s, live=False):
    s.start(0)
    s.do("allow", "*.home.example")
    assert s.give_key()["changed"]
    if live:
        s.do("live", "on")
    folder = s.work / "certs"
    # Everyone may walk through. In a real installation, systemd shows the service its own folders only.
    folder.mkdir()
    folder.chmod(0o755)
    s.do("deliver", str(folder), "--group", GROUP)
    return folder


def get(s, name=NAME):
    s.do("request", name, agent=True)

    def ready():
        c = s.certificate(name)
        return c if c["state"] == "valid" and c["used_by"] and c["used_by"][0]["changed"] else None

    c = wait(ready, 90)
    s.world.check_records()
    return pathlib.Path(c["used_by"][0]["chain_file"]).parent, c


def handing_over(world, s):
    folder = prepare(world, s)
    own, _ = get(s)
    assert own == folder / "sigillum-1", own
    world.check_certificate(own / "fullchain.pem", own / "privkey.pem", [NAME])
    gid = grp.getgrnam(GROUP).gr_gid
    for f, mode in (("fullchain.pem", 0o640), ("privkey.pem", 0o640), ("current/", 0o750)):
        st = (own / f).stat()
        assert st.st_mode & 0o777 == mode and st.st_gid == gid, (f, oct(st.st_mode), st.st_gid)
    second, _ = get(s, "music.home.example")
    assert second == folder / "sigillum-2"
    print("ok: two certificates are in folders of their own, readable for the group only")

    reader = Reader(own)
    keys = {(own / "privkey.pem").read_bytes()}
    for _ in range(12):
        s.do("revoke", NAME)

        def new():
            k = (own / "privkey.pem").read_bytes()
            return k if k not in keys else None

        keys.add(wait(new, 90))
    # The last change is only a moment old.
    wait(lambda: len(reader.pairs) == 13, 10)
    reader.stop()
    assert reader.wrong == 0 and reader.missing == 0 and len(reader.pairs) == 13, (reader.wrong, reader.missing, len(reader.pairs))
    print(f"ok: a program read the files {reader.reads} times during 12 changes. A pair that does not belong together: 0. Missing files: 0. A simple reader that opens the two names one after the other: {reader.two_steps}")

    # Damage of every kind, but not more than two repairs an hour for one certificate.
    (own / "privkey.pem").unlink()
    wait(lambda: (own / "privkey.pem").exists(), 10)
    chain = (own / "fullchain.pem").read_bytes()
    (own / "current" / "fullchain.pem").write_bytes(chain[:10])
    wait(lambda: (own / "fullchain.pem").read_bytes() == chain, 10)
    (own / "current").unlink()
    fault = wait(lambda: next((f for f in s.ask("status")["faults"] if f["code"] == "REPAIR_STOPPED"), None), 10)
    assert fault["about"] == str(own) and not (own / "current").exists(), fault
    s.do("doctor", "--repair", agent=True)
    wait(lambda: (own / "fullchain.pem").exists(), 10)
    s.stop()
    # The stored copy itself.
    f = s.data / "certificates" / f"{NAME}.json"
    f.write_bytes(f.read_bytes()[:-50])
    key = (own / "privkey.pem").read_bytes()
    s.start()
    wait(lambda: s.certificate(NAME)["state"] == "valid", 90)
    wait(lambda: (own / "privkey.pem").read_bytes() != key, 10)
    world.check_certificate(own / "fullchain.pem", own / "privkey.pem", [NAME])
    print("ok: damaged files are repaired twice an hour, then only reported, until somebody asks for a repair. A damaged store gets a new certificate")


def renewing(world, s):
    """Certificates of 90 days, and no advice unless the test gives it."""
    world.on_answer = no_advice
    prepare(world, s, live=True)
    own, c = get(s)
    assert c["is_real"] and c["days_left"] in (89, 90) and "third" in c["renews_because"], c
    first = (own / "privkey.pem").read_bytes()
    s.restart(59 * DAY)
    time.sleep(5)
    assert (own / "privkey.pem").read_bytes() == first, "renewed too early"
    s.restart(60 * DAY + 3600)
    wait(lambda: (own / "privkey.pem").read_bytes() != first, 90)
    world.check_certificate(own / "fullchain.pem", own / "privkey.pem", [NAME])
    print("ok: without advice, a certificate of 90 days is renewed on day 60 and not on day 59")

    s.restart(0)
    s.do("request", "advice.home.example", agent=True)
    wait(lambda: s.certificate("advice.home.example")["state"] == "valid", 90)
    now = int(time.time())
    show = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    window = {"suggestedWindow": {"start": show(now + 20 * DAY), "end": show(now + 21 * DAY)}}
    world.on_answer = lambda method, url, status, headers, body: (200, {"Retry-After": "21600"}, json.dumps(window).encode()) if "renewal" in url.lower() and method == "GET" else (status, headers, body)
    s.restart(2 * DAY)

    def advised():
        c = s.certificate("advice.home.example")
        return c if "advises" in c["renews_because"] else None

    c = wait(advised, 30)
    at = calendar.timegm(time.strptime(c["renews"][:19], "%Y-%m-%dT%H:%M:%S"))
    assert now + 20 * DAY <= at <= now + 21 * DAY, c
    key = pathlib.Path(c["used_by"][0]["key_file"])
    before = key.read_bytes()
    s.restart(at - now - 7200)
    time.sleep(5)
    assert key.read_bytes() == before, "renewed before the advised moment"
    s.restart(at - now + 7200)
    wait(lambda: key.read_bytes() != before, 90)
    print("ok: with advice, it is renewed at the advised moment, on day 20, and not two hours before")


def paused(world, s):
    world.on_answer = no_advice
    prepare(world, s, live=True)
    own, _ = get(s)
    assert s.ask("pause", agent=True)["changed"]
    before = (own / "privkey.pem").read_bytes()
    for words in (["request", "other.home.example"], ["stop", NAME], ["undo"], ["allow", "x.example"], ["live", "off"]):
        answer = s.ask(*words)
        assert answer["code"] == "CHANGES_PAUSED", (words, answer)
    s.restart(61 * DAY)
    wait(lambda: (own / "privkey.pem").read_bytes() != before, 90)
    assert s.ask("status")["paused"], "the stop is gone after a restart"
    world.check_certificate(own / "fullchain.pem", own / "privkey.pem", [NAME])
    world.check_records()
    assert s.ask("resume", agent=True)["code"] == "APPROVAL_NEEDED"
    assert s.ask("resume")["changed"]
    print("ok: during the emergency stop, a certificate is renewed and nothing else changes, also after a restart")


def without_internet(world, s):
    world.on_answer = no_advice
    prepare(world, s, live=True)
    own, _ = get(s)
    before = (own / "privkey.pem").read_bytes()
    world.on_step = offline
    days = {}
    for day in range(60, 82):
        s.restart(day * DAY + 3600)
        wait(lambda: any(f["code"] == "SERVICE_SILENT" for f in s.ask("status")["faults"]), 30)
        days[day] = sorted({f["code"] for f in s.ask("status")["faults"]})
        assert (own / "privkey.pem").read_bytes() == before
        assert ("EXPIRES_SOON" in days[day]) == (day >= 76), (day, days[day])
        assert s.run("doctor")[0] == 1
    world.on_step = lambda *_: None
    # The next attempt comes by itself. The owner does nothing.
    s.restart(81 * DAY + 8 * 3600)
    wait(lambda: (own / "privkey.pem").read_bytes() != before, 90)
    wait(lambda: s.ask("status")["faults"] == [], 30)
    world.check_certificate(own / "fullchain.pem", own / "privkey.pem", [NAME])
    world.check_records()
    first = min(d for d, c in days.items() if "EXPIRES_SOON" in c)
    print(f"ok: 21 days without internet: a fault is shown from day 60, the warning that it ends soon from day {first} of 90, and on day 81 it renews by itself")


assert os.geteuid() == 0, "run this as root in a container or on a test machine"
subprocess.run(["groupadd", "--force", "--system", GROUP], check=True)
for test in (handing_over, renewing, paused, without_internet):
    if len(sys.argv) > 3 and test.__name__ not in sys.argv[3:]:
        continue
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        work.chmod(0o755)
        with World(work, pebble, days=90) as world:
            s = Server(program, world, work)
            try:
                test(world, s)
                s.stop()
            except BaseException:
                print((work / "output.log").read_text()[-4000:])
                print((work / "pebble.log").read_text()[-1500:])
                if s.process:
                    s.process.kill()
                raise
