#!/usr/bin/env python3
"""DNS at a pretend Cloudflare (step 3): only records that Sigillum made are ever removed.

Use: python3 tests/dns.py PROGRAM PEBBLE_FOLDER, with the program from src/drive.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

from world import DNS_KEY, World

program, pebble = os.path.abspath(sys.argv[1]), sys.argv[2]
NAMES = ["*.home.example", "home.example"]


def start(world, data):
    data.mkdir(exist_ok=True)
    p = subprocess.Popen([program, "get", str(data), str(world.services), "real", *NAMES], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    p.stdin.write(DNS_KEY.encode())
    p.stdin.close()
    return p


def finish(p):
    text = p.stdout.read().decode()
    code = p.wait(timeout=300)
    assert DNS_KEY not in text and "PRIVATE KEY" not in text, "a key was shown"
    return code, text


def count_issued(work):
    return (work / "pebble.log").read_text().count("Issued certificate serial")


def stop_at_every_step(world, work):
    """Stops the program by force before and after each request it makes, and starts it again."""
    n, two = 0, 0
    while True:
        data, before, issued = work / f"stop-{n}", len(world.steps), count_issued(work)
        p = start(world, data)

        def on_step(when, method, url):
            if len(world.steps) - before == n + 1:
                p.kill()
                p.wait()

        world.on_step = on_step
        code, _ = finish(p)
        world.on_step = lambda *_: None
        if code == 0:
            break
        assert code == -9, code
        where = world.steps[before + n]
        code, text = finish(start(world, data))
        assert code == 0, (where, text)
        world.check_certificate(data / "fullchain.pem", data / "privkey.pem", NAMES)
        world.check_records()
        made = count_issued(work) - issued
        assert made == 1, (where, f"{made} certificates were made")
        n += 1
    assert n > 40, n
    print(f"ok: stopped by force at {n} moments. Each time there was one certificate, no record of Sigillum was left, and those of the owner stayed")


def hostile(world, work):
    """Cloudflare lies. The records of the owner must stay, whatever it says."""
    owner = world.owners[2]
    zone = world.zones["home.example"]
    calls = []

    def show(body, **more):
        d = json.loads(body)
        d.update(more)
        return json.dumps(d).encode()

    def try_it(name, change, works, reason=""):
        nonlocal calls
        world.on_answer = lambda method, url, status, headers, body: change(method, url, status, headers, body) or (status, headers, body)
        begin = len(world.steps)
        code, text = finish(start(world, work / f"hostile-{len(calls)}"))
        world.on_answer = lambda method, url, status, headers, body: (status, headers, body)
        assert (code == 0) == works and text.startswith(reason), (name, text)
        if code:
            assert text.split(":")[0].replace("_", "").isupper() and text.count("\n") == 1, (name, text)
        assert all(r in world.records for r in world.owners), (name, "a record of the owner is gone")
        for w, m, u in world.steps[begin:]:
            if m == "DELETE":
                assert owner["id"] not in u and ".." not in u, (name, u)
        # Sigillum removes what is left as soon as Cloudflare answers as it should.
        code, text = finish(start(world, work / f"hostile-{len(calls)}"))
        assert code == 0, (name, text)
        world.check_records()
        calls.append(name)

    is_list = lambda method, url: method == "GET" and "/dns_records" in url
    try_it("every record has another id", lambda m, u, s, h, b: (s, h, show(b, result=[{**r, "id": "../../../../zones/" + zone} for r in json.loads(b)["result"]])) if is_list(m, u) else None, True)
    # Then Sigillum cannot read its own record back, and must not ask for the check. This takes ten minutes.
    try_it("other names and texts in the list", lambda m, u, s, h, b: (s, h, show(b, result=[{k: v for k, v in r.items() if k != "zone"} for r in world.owners])) if is_list(m, u) else None, False, "DNS_RECORD_NOT_VISIBLE: ")
    try_it("a made record has the id of the owner's", lambda m, u, s, h, b: (s, h, show(b, result={**json.loads(b)["result"], "id": owner["id"], "name": owner["name"]})) if m == "POST" and "/dns_records" in u else None, True)
    try_it("a zone with another name", lambda m, u, s, h, b: (s, h, show(b, result=[{"id": zone, "name": "other.example"}])) if "/zones?" in u else None, False)
    try_it("a zone with a path as its id", lambda m, u, s, h, b: (s, h, show(b, result=[{"id": "../user", "name": "home.example"}])) if "/zones?" in u else None, False)
    try_it("not JSON", lambda m, u, s, h, b: (200, h, b"<html>") if "/client/" in u else None, False)
    try_it("a list that is null", lambda m, u, s, h, b: (200, h, show(b, result=None)) if is_list(m, u) else None, False)
    try_it("a failure without a reason", lambda m, u, s, h, b: (500, {}, b"") if m == "POST" and "/client/" in u else None, False)
    try_it("a refused removal", lambda m, u, s, h, b: (400, h, json.dumps({"success": False, "errors": [{"code": 1, "message": "\x1b[2Jno\n"}]}).encode()) if m == "DELETE" else None, True)
    try_it("too large", lambda m, u, s, h, b: (200, h, b" " * 3_000_000) if "/client/" in u else None, False)
    print(f"ok: {len(calls)} kinds of wrong answers from Cloudflare changed no record of the owner")


def refused_key(world, work):
    world.key = "another-key"
    code, text = finish(start(world, work / "key"))
    assert code == 1 and text.startswith("DNS_KEY_REFUSED: "), text
    world.key = DNS_KEY
    world.check_records()
    print("ok: a refused key gives", text.strip())


def key_stays_home(world):
    """The DNS key goes to Cloudflare only. The pretend services stop when it goes anywhere else."""
    assert not any(DNS_KEY in u for _, _, u in world.steps)


with tempfile.TemporaryDirectory() as folder:
    work = pathlib.Path(folder)
    # Refused messages would change the number of steps between two runs.
    with World(work, pebble, reject=0) as world:
        try:
            refused_key(world, work)
            hostile(world, work)
            stop_at_every_step(world, work)
            key_stays_home(world)
        except BaseException:
            print((work / "pebble.log").read_text()[-1500:])
            raise
