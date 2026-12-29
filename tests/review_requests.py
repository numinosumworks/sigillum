#!/usr/bin/env python3
"""Tests by the second agent for steps 2 and 3 (B3). Tests 1 to 15 were thought up from the design
alone. Those that start with "code" came from reading the code afterwards.

Use, on Linux: python3 tests/review_requests.py PROGRAM PEBBLE_FOLDER [PART_OF_A_TEST_NAME], with the
program from src/drive. Every test runs, also after one fails. A name test is in
src/review_requests_tests.blood, because the test program allows every name that it gets.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import traceback

from world import DNS_KEY, World

program, pebble = os.path.abspath(sys.argv[1]), sys.argv[2]
only = sys.argv[3] if len(sys.argv) > 3 else ""
NAMES = ["*.home.example"]
tests = []


def test(name):
    return lambda f: tests.append((name, f))


class Place:
    """One test: its own folder, and helpers around the shared pretend services."""

    def __init__(self, world, work):
        self.world, self.work, self.data, self.caught = world, work, work / "data", []
        self.data.mkdir(parents=True)
        self.catcher = world.serve(self.catch)

    def catch(self, method, url, headers, body):
        self.caught.append((method, url, headers.get("Authorization")))
        return 200, {}, b"{}"

    def drive(self, *names, key=DNS_KEY, real="test", env=None, kill=None):
        names = names or NAMES
        p = subprocess.Popen([program, "get", str(self.data), str(self.world.services), real, *names], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        if kill:
            self.world.on_step = lambda when, method, url: (p.kill(), p.wait()) if kill(when, method, url) else None
        p.stdin.write(key.encode())
        p.stdin.close()
        text = p.stdout.read().decode(errors="replace")
        code = p.wait(timeout=300)
        if kill:
            self.world.on_step = lambda *_: None
        assert key not in text and "PRIVATE KEY" not in text, "a key was shown"
        return code, text

    def change(self, change):
        self.world.on_answer = lambda m, u, s, h, b: change(m, u, s, h, b) or (s, h, b)

    def works(self, *names):
        """The services answer as they should again: the next request works, and only the records of the owner are left."""
        self.change(lambda *_: None)
        code, text = self.drive(*names)
        assert code == 0, text
        self.world.check_certificate(self.data / "fullchain.pem", self.data / "privkey.pem", list(names or NAMES))
        self.world.check_records()


def stopped(code, text, *codes):
    assert code == 1 and text.count("\n") == 1 and text.split(":")[0].replace("_", "").isupper(), (code, text)
    assert not codes or text.split(":")[0] in codes, text


def is_list(method, url):
    return method == "GET" and "/dns_records" in url


@test("1 no key in the arguments or the environment of any program")
def _(p):
    seen = set()

    def look(*_):
        for f in pathlib.Path("/proc").glob("[0-9]*"):
            for part in ("cmdline", "environ"):
                try:
                    seen.add((f / part).read_bytes())
                except OSError:
                    pass

    p.world.on_step = look
    try:
        code, text = p.drive()
        assert code == 0, text
        first = (p.data / "privkey.pem").read_text()
        p.change(lambda m, u, s, h, b: (403, {}, b'{"type":"urn:x","detail":"no"}') if u.startswith("/order-plz") else None)
        stopped(*p.drive())
    finally:
        p.world.on_step = lambda *_: None
    everything = b"\n".join(seen)
    assert b"curl\0-q\0" in everything, "curl was never seen, so this test proves nothing"
    secrets = [DNS_KEY, first.splitlines()[1]] + [json.loads(f.read_text())["key"].splitlines()[1] for f in (p.data / "accounts").iterdir()]
    for s in secrets:
        assert s.encode() not in everything, "a key is visible in the list of programs"


@test("2 a DNS key with a quote or a line break never becomes a setting of curl")
def _(p):
    for bad in ['"\noutput = "%s"\nx = "' % (p.work / "written"), "\n", "\\", '"', "\r", "\t"]:
        begin = len(p.world.steps)
        code, text = p.drive(key=DNS_KEY + bad + "end")
        stopped(code, text)
        assert not any("/client/" in u for _, _, u in p.world.steps[begin:]), repr(bad)
    assert not (p.work / "written").exists()


@test("3 settings of a user for curl have no effect")
def _(p):
    (p.work / ".curlrc").write_text('insecure\nproxy = "http://127.0.0.1:1"\n')
    env = {**os.environ, "HOME": str(p.work), "CURL_HOME": str(p.work), "HTTPS_PROXY": "http://127.0.0.1:1", "https_proxy": "http://127.0.0.1:1"}
    code, text = p.drive(env=env)
    assert code == 0, text
    p.world.write_services(ca="")
    try:
        stopped(*p.drive(env=env), "SERVICE_SILENT")
    finally:
        p.world.write_services()


@test("4 no redirect is followed, and no key goes with it")
def _(p):
    for start in ["/dir", "/order-plz", "/client/v4/zones", "/dns-query"]:
        for status in (301, 302, 307, 308):
            if start == "/dns-query":
                continue  # It would wait ten minutes. The same code sends it.
            p.change(lambda m, u, s, h, b: (status, {"Location": p.catcher + "/caught"}, b"") if u.startswith(start) else None)
            stopped(*p.drive())
    assert p.caught == [], p.caught
    p.works()


@test("5 an address with http, or on another server, gets nothing")
def _(p):
    plain = p.world.acme_url.replace("https:", "http:")
    for bad in [p.catcher, plain, p.world.acme_url + "@" + p.catcher.split("//")[1], "HTTPS://" + p.catcher.split("//")[1], "file:///etc/passwd", p.catcher + "#" + p.world.acme_url]:
        for start in ["/dir", "/my-order/"]:
            p.change(lambda m, u, s, h, b: (s, h, b.replace(p.world.acme_url.encode(), bad.encode())) if u.startswith(start) and s == 200 else None)
            stopped(*p.drive(), "ANSWER_DAMAGED")
    assert p.caught == [], p.caught
    p.works()


@test("7 and 8 records of the owner in a wrong answer stay")
def _(p):
    owner = p.world.owners[2]
    made = []

    def lie(m, u, s, h, b):
        if m == "POST" and "/dns_records" in u:
            made.append(json.loads(b)["result"])
        if is_list(m, u) and made:
            ours = made[-1]
            wrong = [{**ours, "id": owner["id"], "name": "home.example"}, {**ours, "id": owner["id"], "content": owner["content"]}, {**ours, "id": owner["id"], "type": "A"},
                     {**ours, "id": owner["id"], "content": ours["content"] + "x"}, {**ours, "id": owner["id"], "name": "x" + ours["name"]}]
            return s, h, json.dumps({"success": True, "result": wrong}).encode()

    p.change(lie)
    begin = len(p.world.steps)
    p.drive()
    assert made
    assert not any(m == "DELETE" for _, m, _ in p.world.steps[begin:]), "something was removed"
    assert all(r in p.world.records for r in p.world.owners)
    p.works()


@test("9 an id never changes the address")
def _(p):
    good = p.world.zones["home.example"]
    for bad in ["../" + good, good + "/dns_records/" + good, good[:-1] + "?", good.upper().replace("0", "A"), good + "\n", "", good[:-1] + "%", 5]:
        p.change(lambda m, u, s, h, b: (s, h, json.dumps({"success": True, "result": [{"id": bad, "name": "home.example"}]}).encode()) if "/zones?" in u else None)
        begin = len(p.world.steps)
        stopped(*p.drive())
        assert not any("dns_records" in u for _, _, u in p.world.steps[begin:]), bad
    p.works()


@test("10 hostile JSON stops the request and leaves no record")
def _(p):
    bodies = [b'{"success":true,"result":' + b"[" * 100000, b'{"success":true,"result":[{"id":1e999}]}', b'\xff\xfe{"success":true}', b'{"success":"true","result":{}}', b'{"success":true,"result":[{', b"null", b"[]", b'{"status":-1,"newNonce":[]}']
    for start in ["/dir", "/my-order/", "/client/v4/zones?", "records"]:
        for body in bodies:
            p.change(lambda m, u, s, h, b: (s, h, body) if (is_list(m, u) if start == "records" else u.startswith(start)) else None)
            stopped(*p.drive())
    p.works()


@test("11 a record that was just made is removed after a stop by force")
def _(p):
    code, _ = p.drive(kill=lambda w, m, u: w == "after" and m == "POST" and "/dns_records" in u)
    assert code == -9 and len(p.world.records) == len(p.world.owners) + 1, code
    p.works()


@test("12 the names in another order do not give a fourth real certificate")
def _(p):
    for names in [["*.home.example", "home.example"], ["home.example", "*.home.example"], ["*.home.example", "home.example"]]:
        code, text = p.drive(*names, real="real")
        assert code == 0, text
    begin = len(p.world.steps)
    stopped(*p.drive("home.example", "*.home.example", real="real"), "CERTIFICATE_LIMIT_REACHED")
    assert not any("order" in u for _, _, u in p.world.steps[begin:])


@test("13 a clock that is wrong in either direction stops everything")
def _(p):
    for date in ["Fri, 01 Jan 2021 00:00:00 GMT", "Tue, 01 Jan 2030 00:00:00 GMT"]:
        p.change(lambda m, u, s, h, b: (s, {**h, "Date": date}, b))
        begin = len(p.world.steps)
        stopped(*p.drive(), "CLOCK_WRONG")
        assert not any(m == "POST" for _, m, _ in p.world.steps[begin:]), "a request was made"
    p.works()


@test("14 a certificate for another key or other names is refused")
def _(p):
    code, text = p.drive()
    assert code == 0, text
    old = (p.data / "fullchain.pem").read_bytes()
    p.change(lambda m, u, s, h, b: (s, h, old) if u.startswith("/certZ/") else None)
    stopped(*p.drive(), "CERTIFICATE_UNFIT")
    assert (p.data / "fullchain.pem").read_bytes() == old
    p.works()


@test("15 text from outside cannot steer the terminal")
def _(p):
    p.change(lambda m, u, s, h, b: (403, {}, json.dumps({"type": "urn:x", "detail": "a\x1b[2Jb\x9b31mc\x7f\r\nd" + "e" * 5000}).encode()) if u.startswith("/order-plz") else None)
    code, text = p.drive()
    stopped(code, text, "REQUEST_REFUSED")
    assert not any(ord(c) < 32 or 127 <= ord(c) < 160 for c in text[:-1]) and len(text) < 500, repr(text)


@test("15b text from outside cannot turn the reading direction around")
def _(p):
    p.change(lambda m, u, s, h, b: (403, {}, json.dumps({"type": "urn:x", "detail": "safe \u202egnihtemos\u2066"}).encode()) if u.startswith("/order-plz") else None)
    _, text = p.drive()
    assert "\u202e" not in text and "\u2066" not in text, ascii(text)


@test("code: the record is read back from the API of Cloudflare before the check, as the assignment says")
def _(p):
    begin = len(p.world.steps)
    code, text = p.drive()
    assert code == 0, text
    steps = [(m, u) for w, m, u in p.world.steps[begin:] if w == "before"]
    made = max(i for i, (m, u) in enumerate(steps) if m == "POST" and "/dns_records" in u)
    check = min(i for i, (m, u) in enumerate(steps) if u.startswith("/chalZ/"))
    assert any(is_list(m, u) for m, u in steps[made:check]), steps[made:check + 1]


@test("code: one empty list from Cloudflare after ten minutes does not leave a record for ever")
def _(p):
    code, _ = p.drive(kill=lambda w, m, u: w == "after" and u.startswith("/dns-query"))
    assert code == -9 and len(p.world.records) == len(p.world.owners) + 1, code
    # As if it was stopped eleven minutes ago.
    file = p.data / "dns-records.json"
    saved = json.loads(file.read_text())
    for r in saved["records"]:
        r["time"] -= 660
    file.write_text(json.dumps(saved))
    lies = []

    def lie(m, u, s, h, b):
        if is_list(m, u) and not lies:
            lies.append(u)
            return s, h, b'{"success":true,"errors":[],"result":[]}'

    p.change(lie)
    code, text = p.drive()
    assert lies and code == 0, text
    p.works()


@test("code: a busy Let's Encrypt is SERVICE_SILENT, also when a number for messages is asked for")
def _(p):
    p.change(lambda m, u, s, h, b: (503, {"Retry-After": "120"}, b'{"type":"urn:ietf:params:acme:error:rateLimited","detail":"Service busy; retry later."}') if u.startswith("/nonce-plz") else None)
    code, text = p.drive()
    stopped(code, text, "SERVICE_SILENT", "CERTIFICATE_LIMIT_REACHED")


@test("code: the attempt after a proof that was not accepted works")
def _(p):
    show = p.world.show_dns
    # Let's Encrypt sees another text than the public DNS.
    p.world.show_dns = lambda name: p.world.dns_admin("/set-txt", {"host": name + ".", "value": "wrong"})
    try:
        stopped(*p.drive(), "REQUEST_REFUSED")
    finally:
        p.world.show_dns = show
    p.works()


failed = []
with tempfile.TemporaryDirectory() as folder:
    work = pathlib.Path(folder)
    with World(work, pebble, reject=0) as world:
        for i, (name, run_it) in enumerate(tests):
            if only not in name:
                continue
            place = Place(world, work / f"test-{i}")
            try:
                run_it(place)
                print("ok:", name)
            except Exception as e:
                failed.append(name)
                where = traceback.extract_tb(e.__traceback__)[-1].lineno
                print(f"FAILED: {name}\n   line {where}: {type(e).__name__} {str(e)[:600]}")
            world.on_answer = lambda m, u, s, h, b: (s, h, b)
            world.on_step = lambda *_: None
            world.records[:] = [dict(r) for r in world.owners]
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
