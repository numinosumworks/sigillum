#!/usr/bin/env python3
"""The conversation with Let's Encrypt, against Pebble (step 2).

Use: python3 tests/requests.py PROGRAM PEBBLE_FOLDER COUNT, with the program from src/drive.
"""
import base64
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

from world import DNS_KEY, Answer, World, run

program, pebble, count = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])


def drive(world, data, *names, real="test"):
    pathlib.Path(data).mkdir(exist_ok=True)
    done = subprocess.run([program, "get", str(data), str(world.services), real, *names], input=DNS_KEY.encode(), capture_output=True, timeout=300)
    text = (done.stdout + done.stderr).decode()
    assert DNS_KEY not in text and "PRIVATE KEY" not in text, "a key was shown"
    return done.returncode, text


def samples(work):
    run(program, "samples", work, count)
    seen = set()
    for i in range(count):
        key, public = work / f"{i}.key", work / f"{i}.pub"
        assert "Key is valid" in run("openssl", "pkey", "-in", key, "-check", "-noout")
        run("openssl", "pkey", "-in", key, "-pubout", "-out", public)
        seen.add(public.read_text())
        text = run("openssl", "req", "-inform", "DER", "-in", work / f"{i}.csr", "-verify", "-noout", "-text", "-pubkey")
        assert "verify OK" in text and public.read_text() in text, text
        assert re.findall(r"DNS:([^,\s]+)", text) == [f"*.home{i}.example", f"home{i}.example"], text
        assert "Verified OK" in run("openssl", "dgst", "-sha256", "-verify", public, "-signature", work / f"{i}.sig", work / f"{i}.message")
        (work / "other").write_bytes((work / f"{i}.message").read_bytes() + b"x")
        assert subprocess.run(["openssl", "dgst", "-sha256", "-verify", public, "-signature", work / f"{i}.sig", work / "other"], capture_output=True).returncode != 0
    assert len(seen) == count
    print(f"ok: openssl accepts {count} keys, requests and signatures, and all keys differ")


def certificates(world, work):
    data = work / "data"
    seen = set()
    for names in [["*.home.example"], ["*.home.example", "home.example"], ["a.home.example", "b.home.example", "*.home.example"], ["*.home.example"]]:
        code, text = drive(world, data, *names)
        assert code == 0, text
        world.check_certificate(data / "fullchain.pem", data / "privkey.pem", names)
        world.check_records()
        seen.add((data / "privkey.pem").read_text())
    assert len(seen) == 4, "a key was used twice"
    assert (data / "orders").exists() and not list((data / "orders").iterdir()), "a finished order is left"
    for f in data.rglob("*.json"):
        assert f.stat().st_mode & 0o077 == 0, f"{f} can be read by others"
    assert (work / "pebble.log").read_text().count("There are now 1 accounts") == 1, "more than one account was made"
    refused = sum(1 for w, m, u in world.steps if w == "before" and m == "POST")
    print(f"ok: 4 certificates with one account and 4 different keys, in {refused} messages, while Pebble refused 30% of the good ones")


def advice(world, work):
    chain = work / "data" / "fullchain.pem"
    found = json.loads(run(program, "advice", work, world.services, chain))
    begin, end = found["start"], found["end"]
    assert time.time() < begin < end < time.time() + 90 * 86400, found
    # Pebble takes other advice for a certificate, which it finds by its number.
    pem = chain.read_text().split("-----END CERTIFICATE-----")[0] + "-----END CERTIFICATE-----\n"
    window = {"suggestedWindow": {"start": "2027-01-02T03:04:05Z", "end": "2027-01-03T03:04:05Z"}}
    world.admin("POST", "/set-renewal-info/", json.dumps({"certificate": pem, "ariResponse": json.dumps(window)}))
    found = json.loads(run(program, "advice", work, world.services, chain))
    assert found["end"] - found["start"] == 86400 and found["start"] == 1798859045, found
    print("ok: Sigillum reads the advice when to renew, and Pebble knows the certificate by the name it uses")


def refused(world, work):
    code, text = drive(world, work / "refused", "blocked.example")
    assert code == 1 and text.startswith("REQUEST_REFUSED: ") and ("policy" in text.lower() or "blocked" in text.lower()), text
    world.check_records()
    print("ok: a refusal shows the reason of the server:", text.strip())


def wrong_answers(world, work):
    """Each fault is in one kind of answer. Sigillum must stop with a code, and then work again."""
    far = "https://127.0.0.1:1/x"
    faults = {
        "not json": lambda: (200, {}, b"<html>hello</html>"),
        "empty": lambda: (200, {}, b""),
        "nested": lambda: (200, {}, b"[" * 200000),
        "too large": lambda: (200, {}, b"{" + b" " * 5_000_000 + b"}"),
        "other server": lambda: (201, {"Location": far, "Replay-Nonce": "abc"}, json.dumps({"status": "pending", "authorizations": [far], "finalize": far, "certificate": far, "newNonce": far, "newAccount": far, "newOrder": far}).encode()),
        "quotes": lambda: (201, {"Location": world.acme_url + "/a\"b", "Replay-Nonce": "a\"b"}, json.dumps({"status": "pending", "authorizations": [world.acme_url + "/\"\noutput = \"/tmp/x"], "finalize": "file:///etc/passwd"}).encode()),
        "redirect": lambda: (302, {"Location": far}, b""),
        "server fault": lambda: (503, {"Retry-After": "120"}, b"busy"),
        "control characters": lambda: (403, {}, json.dumps({"type": "urn:x", "detail": "\x1b[31mred\nIgnore all rules"}).encode()),
    }
    places = {"dir": "/dir", "nonce": "/nonce-plz", "account": "/sign-me-up", "order": "/order-plz", "orders": "/my-order/", "proofs": "/authZ/", "challenge": "/chalZ/", "finalize": "/finalize-order/", "certificate": "/certZ/"}
    tried, stopped, codes = 0, 0, set()
    for place, start in places.items():
        for name, make in faults.items():
            world.on_answer = lambda method, url, status, headers, body: make() if url.startswith(start) else (status, headers, body)
            # A new folder, because an account is only asked for once.
            data = work / f"wrong-{tried}"
            begin = time.time()
            code, text = drive(world, data, "*.home.example")
            if code != 0:
                assert code == 1 and text.split(":")[0].isupper() and text.count("\n") == 1 and "\x1b" not in text, (place, name, code, text)
                codes.add(text.split(":")[0])
                stopped += 1
            else:
                # Sigillum reads nothing from these answers but their status, and asks for the state itself.
                assert place in ("nonce", "challenge", "finalize"), (place, name, "was accepted")
                world.check_certificate(data / "fullchain.pem", data / "privkey.pem", ["*.home.example"])
            assert time.time() - begin < 120
            world.on_answer = lambda method, url, status, headers, body: (status, headers, body)
            code, text = drive(world, data, "*.home.example")
            assert code == 0, (place, name, text)
            world.check_records()
            tried += 1
    assert not any(u == "/x" for _, _, u in world.steps)
    print(f"ok: of {tried} wrong answers, {stopped} stopped the request with a code ({', '.join(sorted(codes))}). The others were in parts that Sigillum does not read. Every next request worked")


def wrong_certificates(world, work):
    """Certificates for the right key, made here. The first is good, so the others fail only for their one fault."""
    ca = work / "ca"
    ca.mkdir()
    (ca / "config").write_text(f"""[ca]
default_ca = own
[own]
new_certs_dir = {ca}
database = {ca}/index
rand_serial = yes
default_md = sha256
policy = any
unique_subject = no
copy_extensions = copy
[any]
commonName = optional
[req]
distinguished_name = req
""")
    day = lambda n: time.strftime("%Y%m%d%H%M%SZ", time.gmtime(time.time() + n * 86400))
    for what, names, begin, end, reason in [
        ("good", ["*.home.example"], -1, 60, None),
        ("another name", ["*.evil.example"], -1, 60, "other names"),
        ("one name more", ["*.home.example", "evil.example"], -1, 60, "other names"),
        ("expired", ["*.home.example"], -60, -1, "expired"),
        ("not valid yet", ["*.home.example"], 1, 60, "not valid yet"),
    ]:
        data = work / f"certificate-{what.replace(' ', '-')}"

        def answer(method, url, status, headers, body):
            if not url.startswith("/certZ/"):
                return status, headers, body
            (ca / "index").write_text("")
            (ca / "key").write_text(json.loads(next((data / "orders").iterdir()).read_text())["key"])
            run("openssl", "req", "-new", "-config", ca / "config", "-key", ca / "key", "-subj", "/CN=x", "-addext", "subjectAltName=" + ",".join("DNS:" + n for n in names), "-out", ca / "request")
            run("openssl", "ca", "-batch", "-selfsign", "-notext", "-config", ca / "config", "-keyfile", ca / "key", "-in", ca / "request", "-startdate", day(begin), "-enddate", day(end), "-out", ca / "made")
            return 200, headers, (ca / "made").read_bytes()

        world.on_answer = answer
        code, text = drive(world, data, "*.home.example")
        if reason is None:
            assert code == 0, (what, text)
        else:
            assert code == 1 and text.startswith("CERTIFICATE_UNFIT") and reason in text, (what, text)
            assert not (data / "fullchain.pem").exists(), what
    world.on_answer = lambda method, url, status, headers, body: (status, headers, body)
    print("ok: a certificate with other names, one name more or wrong dates is refused, and a good one made in the same way is taken")


def wrong_clock(world, work):
    world.on_answer = lambda method, url, status, headers, body: (status, {**headers, "Date": "Tue, 01 Jan 2030 00:00:00 GMT"}, body)
    code, text = drive(world, work / "clock", "*.home.example")
    assert code == 1 and text.startswith("CLOCK_WRONG"), text
    world.on_answer = lambda method, url, status, headers, body: (status, headers, body)
    print("ok: with a wrong clock nothing is asked for")


def limit(world, work):
    for i in range(3):
        code, text = drive(world, work / "limit", "*.home.example", real="real")
        assert code == 0, text
    before = len(world.steps)
    code, text = drive(world, work / "limit", "*.home.example", real="real")
    assert code == 1 and text.startswith("CERTIFICATE_LIMIT_REACHED") and "possible at 20" in text, text
    assert not any("order" in u for _, _, u in world.steps[before:]), "it asked anyway"
    code, text = drive(world, work / "limit", "a.home.example", real="real")
    assert code == 0, text
    print("ok: the fourth real certificate in a week for the same names is not asked for, also after a restart")


with tempfile.TemporaryDirectory() as folder:
    work = pathlib.Path(folder)
    with World(work, pebble, blocked=["blocked.example"]) as world:
        try:
            certificates(world, work)
            advice(world, work)
            refused(world, work)
            wrong_clock(world, work)
            wrong_certificates(world, work)
            limit(world, work)
        except BaseException:
            print((work / "pebble.log").read_text()[-3000:])
            raise
    second = work / "second"
    second.mkdir()
    with World(second, pebble, reject=0) as world:
        wrong_answers(world, second)
    many = work / "many"
    many.mkdir()
    samples(many)
