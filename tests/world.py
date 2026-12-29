"""Everything on the internet that Sigillum talks to, as pretend services on 127.0.0.1.

- Pebble, the test server of Let's Encrypt, behind a proxy that can break or change its answers
- a pretend Cloudflare: the part of its API for DNS records, and its public DNS service over HTTPS

`World.on_step` is called twice for every request that Sigillum makes: before it does anything, and
when it is done but not answered yet. Tests stop Sigillum there, or change the answer.
"""
import http.client
import http.server
import json
import os
import pathlib
import re
import secrets
import socket
import ssl
import subprocess
import threading
import time
import urllib.parse
import urllib.request

# Made up for these tests. They are searched for in everything that Sigillum shows.
DNS_KEY = "planted-dns-key-" + "Zq7" * 8


def run(*command, **more):
    done = subprocess.run([str(c) for c in command], capture_output=True, **more)
    if done.returncode != 0:
        raise AssertionError(f"failed: {command}\n{done.stdout.decode(errors='replace')}\n{done.stderr.decode(errors='replace')}")
    return done.stdout.decode(errors="replace") + done.stderr.decode(errors="replace")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Answer(Exception):
    """Raised by `on_step` to answer something else."""

    def __init__(self, status, body=b"", headers=None, hang=0):
        self.status, self.body, self.headers, self.hang = status, body, headers or {}, hang


class World:
    def __init__(self, work, pebble, reject=30, blocked=(), address="127.0.0.1", days=None):
        self.work, self.pebble, self.address = pathlib.Path(work), pathlib.Path(pebble).absolute(), address
        self.on_step = lambda when, method, url: None
        self.on_answer = lambda method, url, status, headers, body: (status, headers, body)
        self.steps, self.lock = [], threading.RLock()
        self.zones = {"home.example": secrets.token_hex(16)}
        # A record of the owner that looks like one of Sigillum, and others.
        self.records = []
        for name, kind, content in [("home.example", "A", "192.0.2.1"), ("home.example", "TXT", "v=spf1 -all"), ("_acme-challenge.home.example", "TXT", "the-owner-made-this-one")]:
            self.add_record("home.example", name, kind, content)
        self.owners = [dict(r) for r in self.records]
        self.key, self.is_visible, self.programs, self.servers = DNS_KEY, True, [], []
        run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-keyout", self.work / "web.key", "-out", self.work / "web.pem", "-days", "2",
            "-subj", "/CN=test", "-addext", f"subjectAltName=IP:127.0.0.1,IP:{address}")
        self.ca = self.work / "web.pem"
        ports = {n: free_port() for n in ["acme", "admin", "dns", "dnsadmin"]}
        self.ports = ports
        config = {"pebble": {"listenAddress": f"127.0.0.1:{ports['acme']}", "managementListenAddress": f"127.0.0.1:{ports['admin']}", "certificate": str(self.ca), "privateKey": str(self.work / "web.key"),
                             "httpPort": 5002, "tlsPort": 5001, "ocspResponderURL": "", "externalAccountBindingRequired": False, "domainBlocklist": list(blocked)}}
        if days:
            # Without it, a certificate of Pebble is valid for five years.
            config["pebble"]["certificateValidityPeriod"] = days * 86400
        (self.work / "pebble.json").write_text(json.dumps(config))
        self.log = open(self.work / "pebble.log", "w")
        quiet = {"stdout": self.log, "stderr": subprocess.STDOUT}
        self.programs.append(subprocess.Popen([self.pebble / "pebble-challtestsrv", "-management", f"127.0.0.1:{ports['dnsadmin']}", "-dnsserver", f"127.0.0.1:{ports['dns']}", "-doh", "", "-http01", "", "-https01", "", "-tlsalpn01", ""], **quiet))
        self.programs.append(subprocess.Popen([self.pebble / "pebble", "-config", self.work / "pebble.json", "-dnsserver", f"127.0.0.1:{ports['dns']}"],
                                              env={**os.environ, "PEBBLE_VA_NOSLEEP": "1", "PEBBLE_WFE_NONCEREJECT": str(reject)}, **quiet))
        self.acme_url = self.serve(self.pass_to_pebble)
        self.cloudflare_url = self.serve(self.cloudflare)
        for _ in range(200):
            try:
                self.admin("GET", "/roots/0")
                self.dns_admin("/clear-txt", {"host": "ready.example."})
                break
            except OSError:
                time.sleep(0.05)
        (self.work / "root.pem").write_bytes(self.admin("GET", "/roots/0"))
        self.services = self.work / "services.json"
        self.write_services()

    def write_services(self, **more):
        self.services.write_text(json.dumps({"letsencrypt": f"{self.acme_url}/dir", "letsencrypt_test": f"{self.acme_url}/dir", "cloudflare": f"{self.cloudflare_url}/client/v4",
                                             "public_dns": f"{self.cloudflare_url}/dns-query", "ca": str(self.ca), **more}))
        self.services.chmod(0o644)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for p in self.programs:
            p.kill()
        for s in self.servers:
            s.shutdown()

    def admin(self, method, path, body=None):
        c = http.client.HTTPSConnection("127.0.0.1", self.ports["admin"], context=ssl._create_unverified_context(), timeout=10)
        c.request(method, path, body, {"User-Agent": "test"})
        r = c.getresponse()
        text = r.read()
        assert r.status == 200, (path, r.status, text)
        return text

    def dns_admin(self, path, body):
        urllib.request.urlopen(f"http://127.0.0.1:{self.ports['dnsadmin']}{path}", json.dumps(body).encode(), timeout=10).read()

    def serve(self, answer):
        world = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def do(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                url = self.path
                try:
                    world.step("before", self.command, url)
                    status, headers, out = answer(self.command, url, self.headers, body)
                    status, headers, out = world.on_answer(self.command, url, status, dict(headers), out)
                    world.step("after", self.command, url)
                except Answer as a:
                    status, headers, out = a.status, a.headers, a.body
                    time.sleep(a.hang)
                try:
                    self.send_response_only(status)
                    if "Date" not in headers:
                        self.send_header("Date", self.date_time_string())
                    for k, v in headers.items():
                        self.send_header(k, v)
                    self.send_header("Content-Length", str(len(out)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(out)
                except OSError:
                    pass
                self.close_connection = True

            do_GET = do_POST = do_DELETE = do_HEAD = do_PUT = do_PATCH = do

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *_):
                pass

        server = Server((self.address, 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.work / "web.pem", self.work / "web.key")
        server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.servers.append(server)
        return f"https://{self.address}:{server.server_port}"

    def step(self, when, method, url):
        with self.lock:
            self.steps.append((when, method, url))
            self.on_step(when, method, url)

    # Pebble

    def pass_to_pebble(self, method, url, headers, body):
        c = http.client.HTTPSConnection("127.0.0.1", self.ports["acme"], context=ssl._create_unverified_context(), timeout=30)
        # Pebble builds its addresses from this name, so they all lead through here.
        c.request(method, url, body, {"Host": headers["Host"], "Content-Type": headers.get("Content-Type", ""), "User-Agent": "proxy"})
        r = c.getresponse()
        out = r.read()
        return r.status, {k: v for k, v in r.getheaders() if k.lower() in ("replay-nonce", "location", "retry-after", "content-type", "link", "date")}, out

    # Cloudflare

    def add_record(self, zone, name, kind, content):
        r = {"id": secrets.token_hex(16), "zone": self.zones[zone], "name": name, "type": kind, "content": content}
        self.records.append(r)
        return r

    def show_dns(self, name):
        """Gives the records of a name to the DNS server that Pebble asks."""
        self.dns_admin("/clear-txt", {"host": name + "."})
        for r in self.records:
            if r["name"] == name and r["type"] == "TXT":
                self.dns_admin("/set-txt", {"host": name + ".", "value": r["content"].strip('"')})

    def cloudflare(self, method, url, headers, body):
        def say(status, result, code=0, message=""):
            errors = [{"code": code, "message": message}] if code else []
            return status, {"Content-Type": "application/json"}, json.dumps({"success": not errors, "errors": errors, "messages": [], "result": result}).encode()

        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        if parts.path == "/dns-query":
            assert headers.get("Authorization") is None, "the DNS key went to the public DNS service"
            found = [r for r in self.records if r["name"] == query["name"] and r["type"] == "TXT"] if self.is_visible else []
            return 200, {"Content-Type": "application/dns-json"}, json.dumps({"Status": 0 if found else 3, "Answer": [{"name": r["name"], "type": 16, "TTL": 60, "data": '"%s"' % r["content"].strip('"')} for r in found]} if found else {"Status": 3}).encode()
        if headers.get("Authorization") != f"Bearer {self.key}":
            return say(403, None, 9109, "Invalid access token")
        path = parts.path.removeprefix("/client/v4")
        if path == "/zones" and method == "GET":
            return say(200, [{"id": i, "name": n, "status": "active"} for n, i in self.zones.items() if n == query["name"]])
        m = re.fullmatch(r"/zones/([0-9a-f]{32})/dns_records(?:/([0-9a-f]{32}))?", path)
        if not m or m[1] not in self.zones.values():
            return say(404, None, 7003, "Could not route to that address")
        with self.lock:
            if method == "GET":
                return say(200, [{k: v for k, v in r.items() if k != "zone"} for r in self.records if r["zone"] == m[1] and r["name"] == query.get("name", r["name"]) and r["type"] == query.get("type", r["type"])])
            if method == "POST":
                new = json.loads(body)
                if any(r["name"] == new["name"] and r["content"].strip('"') == new["content"].strip('"') for r in self.records):
                    return say(400, None, 81058, "An identical record already exists.")
                r = {"id": secrets.token_hex(16), "zone": m[1], "name": new["name"], "type": new["type"], "content": new["content"]}
                self.records.append(r)
                self.show_dns(r["name"])
                return say(200, {k: v for k, v in r.items() if k != "zone"})
            if method == "DELETE" and m[2]:
                gone = [r for r in self.records if r["id"] == m[2]]
                if not gone:
                    return say(404, None, 81044, "Record does not exist.")
                self.records.remove(gone[0])
                self.show_dns(gone[0]["name"])
                return say(200, {"id": m[2]})
        return say(405, None, 10405, "Method not allowed")

    def check_records(self):
        """Every record of the owner is still there, and nothing else."""
        assert self.records == self.owners, [r for r in self.records if r not in self.owners] or "a record of the owner is gone"

    def check_certificate(self, chain, key, names):
        """`openssl` accepts the certificate, for exactly these names, and it fits the key."""
        assert "OK" in run("openssl", "verify", "-CAfile", self.work / "root.pem", "-untrusted", chain, chain)
        assert run("openssl", "x509", "-in", chain, "-noout", "-pubkey") == run("openssl", "pkey", "-in", key, "-pubout")
        found = re.findall(r"DNS:([^,\s]+)", run("openssl", "x509", "-in", chain, "-noout", "-ext", "subjectAltName"))
        assert sorted(found) == sorted(names), (found, names)
