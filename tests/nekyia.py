#!/usr/bin/env python3
"""Sigillum and the real Nekyia on one machine with systemd (step 7, and the pair test of rule L8).

Use: sudo python3 tests/nekyia.py SIGILLUM NEKYIA PEBBLE_FOLDER

SIGILLUM and NEKYIA are the two programs. Only for a throwaway machine: both are installed as services.
A certificate from Sigillum is used by Nekyia without a restart, no visitor notices a renewal, and an
agent that may use both programs cannot read the key.
"""
import http.server
import json
import pathlib
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from world import DNS_KEY, World

SIGILLUM, NEKYIA, PEBBLE = sys.argv[1:4]
KEYS, NAME = pathlib.Path("/etc/nekyia/certificates"), "photos.home.example"
OWN = KEYS / "sigillum-1"
SERVICE = 18099
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words, user=None, text=None):
    line = (["runuser", "-u", user, "--"] if user else []) + [str(w) for w in words]
    return subprocess.run(line, capture_output=True, text=True, timeout=400, cwd="/", input=text)


def tool(*words, user=None, text=None):
    done = run(*words, "--json", user=user, text=text)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def confirmed(*words, user=None):
    preview = tool(*words, user=user)
    return tool(*words, "--confirm", preview["confirm"], user=user) if preview.get("confirm") else preview


def wait(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.2)
    return False


def main_pid(name):
    return run("systemctl", "show", "--property=MainPID", "--value", name).stdout.strip()


class Service(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "5")
        self.end_headers()
        self.wfile.write(b"hello")

    def log_message(self, *_):
        pass


def visit(trusted):
    """Asks for the page as a browser does. Returns the page and the number of the certificate."""
    context = ssl.create_default_context(cafile=str(trusted))
    # The certificates of Pebble's own authority are simpler than newer versions of Python want.
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    with socket.create_connection(("127.0.0.1", 443), timeout=10) as plain:
        with context.wrap_socket(plain, server_hostname=NAME) as secure:
            serial = secure.getpeercert()["serialNumber"]
            secure.sendall(f"GET / HTTP/1.1\r\nHost: {NAME}\r\nConnection: close\r\n\r\n".encode())
            answer = b""
            while part := secure.recv(4096):
                answer += part
    return answer.startswith(b"HTTP/1.1 200") and answer.endswith(b"hello"), serial


def try_visit(trusted):
    try:
        return visit(trusted)
    except OSError as error:
        return False, str(error)


def serial_of(chain):
    return run("openssl", "x509", "-in", chain, "-noout", "-serial").stdout.strip().split("=")[-1]


def agent_reads_keys():
    """Which of the ways to a private key work for an agent in the groups of both programs."""
    ways = {"cat": ("cat", OWN / "privkey.pem"), "current": ("cat", OWN / "current" / "privkey.pem"), "list": ("ls", KEYS), "list inside": ("ls", OWN), "copy": ("cp", OWN / "privkey.pem", "/tmp/stolen"),
            "group": ("sg", "nekyia-keys", "-c", f"cat {OWN}/privkey.pem"), "write": ("sh", "-c", f"echo x > {OWN}/x"), "data": ("ls", "/var/lib/sigillum"), "mounts": ("sh", "-c", "cat /var/lib/sigillum-folders/*/*/privkey.pem"),
            "memory of Nekyia": ("sh", "-c", f"cat /proc/{main_pid('nekyia')}/environ"), "memory of Sigillum": ("sh", "-c", f"cat /proc/{main_pid('sigillum')}/environ")}
    return [name for name, words in ways.items() if run(*words, user="agent").returncode == 0]


class Visitor(threading.Thread):
    """Visits the page all the time, and counts what goes wrong."""

    def __init__(self, trusted):
        super().__init__(daemon=True)
        self.trusted, self.visits, self.wrong, self.serials, self.is_over = trusted, 0, [], set(), False

    def run(self):
        while not self.is_over:
            good, serial = try_visit(self.trusted)
            self.visits += 1
            if good:
                self.serials.add(serial)
            else:
                self.wrong.append(serial)

    def stop(self):
        self.is_over = True
        self.join()


threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", SERVICE), Service).serve_forever, daemon=True).start()
run("useradd", "--create-home", "agent")
for program in (NEKYIA, SIGILLUM):
    answer = tool(program, "install")
    check(f"{pathlib.Path(program).name} is installed", answer.get("changed"), answer)
for group in ("nekyia", "sigillum"):
    run("usermod", "--append", "--groups", group, "agent")

with tempfile.TemporaryDirectory(dir="/opt") as folder:
    work = pathlib.Path(folder)
    work.chmod(0o755)
    with World(work, PEBBLE, days=90) as world:
        root = work / "root.pem"
        run("install", "-m", "0644", world.services, "/etc/sigillum/test-services.json")
        run("systemctl", "restart", "sigillum")
        check("Sigillum starts", wait(lambda: tool("sigillum", "status").get("ok")), tool("sigillum", "status"))

        # The owner prepares both, and the agent does the rest.
        for words in (("nekyia", "allow", "*.home.example"), ("nekyia", "https", "on"), ("sigillum", "allow", "*.home.example")):
            answer = confirmed(*words)
            check(f"the owner runs {' '.join(words)}", answer.get("changed"), answer)
        check("the owner gives the DNS key", tool("sigillum", "dns-key", text=DNS_KEY + "\n").get("changed"))
        refused = tool("sigillum", "deliver", str(KEYS), "--group", "nekyia")
        check("the group of Nekyia's agents gets no keys", refused.get("code") == "GROUP_NOT_SAFE", refused)
        answer = confirmed("sigillum", "deliver", str(KEYS), "--group", "nekyia-keys")
        check("the owner hands certificates to Nekyia", answer.get("changed"), answer)
        pid = main_pid("nekyia")
        answer = confirmed("nekyia", "expose", NAME, "--to", f"127.0.0.1:{SERVICE}", user="agent")
        check("the agent makes the service reachable", answer.get("changed"), answer)
        answer = confirmed("sigillum", "request", NAME, user="agent")
        check("the agent requests a certificate", answer.get("changed"), answer)
        check("a browser that trusts Pebble sees the page", wait(lambda: try_visit(root)[0], 120), (try_visit(root), tool("sigillum", "status"), tool("nekyia", "status")))
        first = serial_of(OWN / "fullchain.pem")
        check("with the certificate from Sigillum", try_visit(root)[1] == first, (try_visit(root), first))
        check("the agent cannot read the key in any way", agent_reads_keys() == [], agent_reads_keys())

        # A new certificate while somebody visits all the time.
        visitor = Visitor(root)
        visitor.start()
        answer = confirmed("sigillum", "revoke", NAME)
        check("the owner declares it invalid", answer.get("ok"), answer)
        check("Sigillum gets a new one", wait(lambda: serial_of(OWN / "fullchain.pem") not in ("", first), 120), tool("sigillum", "status"))
        second = serial_of(OWN / "fullchain.pem")
        check("Nekyia uses the new one", wait(lambda: try_visit(root)[1] == second, 60), (try_visit(root), second, tool("nekyia", "status")))
        time.sleep(3)
        visitor.stop()
        check(f"none of {visitor.visits} visits failed meanwhile", visitor.visits > 20 and not visitor.wrong and visitor.serials == {first, second}, (visitor.visits, visitor.wrong[:5], visitor.serials))
        check("Nekyia was not restarted", main_pid("nekyia") == pid)
        check("Nekyia shows no fault", tool("nekyia", "status").get("faults") == [], tool("nekyia", "status").get("faults"))
        check("the agent still cannot read the key", agent_reads_keys() == [], agent_reads_keys())
        world.check_records()

        answer = confirmed("sigillum", "uninstall", "--with-data")
        check("Sigillum is removed", answer.get("changed"), answer)
        time.sleep(3)
        check("and Nekyia still shows the page", try_visit(root) == (True, second), try_visit(root))

if failed:
    for name in ("sigillum", "nekyia"):
        print(run("journalctl", f"--unit={name}", "--no-pager", "--lines=60").stdout)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
