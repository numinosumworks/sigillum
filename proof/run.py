#!/usr/bin/env python3
"""The throwaway test: openssl checks what Blood makes, and Pebble gives a certificate.

Use: python3 proof/run.py PROGRAM PEBBLE_FOLDER COUNT
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

program, pebble, count = os.path.abspath(sys.argv[1]), pathlib.Path(sys.argv[2]).absolute(), int(sys.argv[3])


def run(*command, **more):
    done = subprocess.run([str(c) for c in command], capture_output=True, **more)
    if done.returncode != 0:
        sys.exit(f"failed: {command}\n{done.stdout.decode()}\n{done.stderr.decode()}")
    return done.stdout.decode() + done.stderr.decode()


def samples(work):
    run(program, "samples", work, count)
    seen = set()
    for i in range(count):
        key, csr, public = work / f"{i}.key", work / f"{i}.csr", work / f"{i}.pub"
        assert "Key is valid" in run("openssl", "pkey", "-in", key, "-check", "-noout")
        run("openssl", "pkey", "-in", key, "-pubout", "-out", public)
        seen.add(public.read_text())
        text = run("openssl", "req", "-in", csr, "-verify", "-noout", "-text", "-pubkey")
        assert "verify OK" in text, text
        assert public.read_text() in text, text
        assert re.findall(r"DNS:([^,\s]+)", text) == [f"*.home{i}.example", f"home{i}.example"], text
        assert "Verified OK" in run("openssl", "dgst", "-sha256", "-verify", public, "-signature", work / f"{i}.sig", work / f"{i}.message")
        # A check that accepts everything would prove nothing.
        (work / "other").write_bytes((work / f"{i}.message").read_bytes() + b"x")
        wrong = subprocess.run(["openssl", "dgst", "-sha256", "-verify", public, "-signature", work / f"{i}.sig", work / "other"], capture_output=True)
        assert wrong.returncode != 0
    assert len(seen) == count, "two keys are the same"
    print(f"ok: openssl accepts {count} keys, requests and signatures, and all keys differ")


def certificate(work):
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-keyout", work / "web.key", "-out", work / "web.pem",
        "-days", "2", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1")
    config = {"pebble": {"listenAddress": "127.0.0.1:14000", "managementListenAddress": "127.0.0.1:15000", "certificate": str(work / "web.pem"), "privateKey": str(work / "web.key"),
                         "httpPort": 5002, "tlsPort": 5001, "ocspResponderURL": "", "externalAccountBindingRequired": False}}
    (work / "pebble.json").write_text(json.dumps(config))
    quiet = {"stdout": open(work / "log", "w"), "stderr": subprocess.STDOUT}
    dns = subprocess.Popen([pebble / "pebble-challtestsrv", "-management", "127.0.0.1:8055", "-dnsserver", "127.0.0.1:8053", "-doh", "", "-http01", "", "-https01", "", "-tlsalpn01", ""], **quiet)
    acme = subprocess.Popen([pebble / "pebble", "-config", work / "pebble.json", "-dnsserver", "127.0.0.1:8053"], env={**os.environ, "PEBBLE_VA_NOSLEEP": "1", "PEBBLE_WFE_NONCEREJECT": "30"}, **quiet)
    try:
        for _ in range(100):
            if subprocess.run(["curl", "-sk", "https://127.0.0.1:14000/dir"], capture_output=True).returncode == 0:
                break
            time.sleep(0.1)
        run(program, "get", "https://127.0.0.1:14000/dir", "*.home.example", "http://127.0.0.1:8055", work / "web.pem", work)
        (work / "root.pem").write_text(run("curl", "-sk", "https://127.0.0.1:15000/roots/0"))
        chain, key = work / "fullchain.pem", work / "privkey.pem"
        assert "OK" in run("openssl", "verify", "-CAfile", work / "root.pem", "-untrusted", chain, "-verify_hostname", "photos.home.example", chain)
        assert run("openssl", "x509", "-in", chain, "-noout", "-pubkey") == run("openssl", "pkey", "-in", key, "-pubout")
        print("ok: openssl accepts the certificate from Pebble, and it fits the key")
        print(run("openssl", "x509", "-in", chain, "-noout", "-ext", "subjectAltName", "-dates").strip())
    except SystemExit:
        print((work / "log").read_text()[-3000:])
        raise
    finally:
        acme.kill()
        dns.kill()


with tempfile.TemporaryDirectory() as folder:
    os.chmod(folder, 0o755)
    certificate(pathlib.Path(folder))
    started = time.time()
    samples(pathlib.Path(folder))
    print(f"the samples took {time.time() - started:.0f} seconds")
