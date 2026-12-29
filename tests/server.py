"""Starts `sigillum serve` and talks to it with its own commands, as the owner or as an agent."""
import json
import os
import pathlib
import pwd
import subprocess
import threading
import time

from world import DNS_KEY

# As in a real installation: Sigillum has a user of its own, and an agent is only in its group.
AGENT = 12345
subprocess.run("getent passwd sigillum >/dev/null || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin sigillum", shell=True, check=True)
SERVICE = pwd.getpwnam("sigillum")


def wait(what, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        found = what()
        if found:
            return found
        time.sleep(0.2)
    raise AssertionError(f"did not happen in {seconds} seconds")


class Server:
    def __init__(self, program, world, work):
        self.program, self.world, self.work = program, world, pathlib.Path(work)
        home = self.work / "home"
        home.mkdir()
        home.chmod(0o755)
        os.chown(home, SERVICE.pw_uid, SERVICE.pw_gid)
        self.data, self.socket = home / "data", home / "s"
        self.shown, self.process, self.ahead = [], None, 0

    def start(self, ahead=None):
        if ahead is not None:
            self.ahead = ahead
        self.world.write_services(clock_ahead=self.ahead)
        self.output = open(self.work / "output.log", "ab")
        self.process = subprocess.Popen([self.program, "serve", "--data", self.data, "--socket", self.socket, "--services", self.world.services], stdout=self.output, stderr=self.output, umask=0o027, user=SERVICE.pw_uid, group=SERVICE.pw_gid, extra_groups=[])
        wait(self.socket.exists, 20)
        wait(lambda: self.ask("status").get("ok"), 20)

    def stop(self):
        self.process.terminate()
        assert self.process.wait(30) == 0

    def restart(self, ahead=None):
        self.stop()
        self.start(ahead)

    def run(self, *words, agent=False, text=None, json_too=True):
        who = {"user": AGENT, "group": SERVICE.pw_gid, "extra_groups": []} if agent else {}
        done = subprocess.run([self.program, *words, "--socket", self.socket, *(["--json"] if json_too else [])], input=(text or "").encode(), capture_output=True, timeout=400, cwd=self.work, **who)
        out = (done.stdout + done.stderr).decode()
        self.shown.append(out)
        return done.returncode, out

    def ask(self, *words, **more):
        code, out = self.run(*words, **more)
        answer = json.loads(out)
        assert answer["v"] == 1 and (code == 2) == (not answer["ok"]) and "\n" not in out.strip(), (words, code, out)
        return answer

    def do(self, *words, **more):
        """Asks for the preview, and confirms it."""
        preview = self.ask(*words, **more)
        assert preview["ok"] and preview.get("confirm"), (words, preview)
        done = self.ask(*words, "--confirm", preview["confirm"], **more)
        assert done["ok"] and done["changed"], (words, done)
        return done

    def give_key(self, key=DNS_KEY):
        return self.ask("dns-key", text=key + "\n")

    def certificate(self, name):
        return next((c for c in self.ask("certificates")["certificates"] if c["certificate"] == name), {"state": "none"})

    def raw(self, line, agent=True):
        """Sends one line to the socket, without the command."""
        code = "import socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.connect(sys.argv[1])\ns.sendall(sys.stdin.buffer.read())\nb=b''\nwhile True:\n d=s.recv(65536)\n if not d: break\n b+=d\nsys.stdout.buffer.write(b)"
        who = {"user": AGENT, "group": SERVICE.pw_gid, "extra_groups": []} if agent else {}
        done = subprocess.run(["python3", "-c", code, str(self.socket)], input=line, capture_output=True, timeout=60, **who)
        self.shown.append(done.stdout.decode(errors="replace"))
        return done.stdout


class Watcher:
    """Looks for keys in the arguments and the environment of every program that runs."""

    def __init__(self):
        self.found, self.looks, self.busy = [], 0, True
        self.thread = threading.Thread(target=self.look, daemon=True)
        self.thread.start()

    def look(self):
        while self.busy:
            for p in os.listdir("/proc"):
                if not p.isdigit() or int(p) == os.getpid():
                    continue
                for part in ("cmdline", "environ"):
                    try:
                        text = open(f"/proc/{p}/{part}", "rb").read()
                    except OSError:
                        continue
                    self.looks += 1
                    if DNS_KEY.encode() in text or b"PRIVATE KEY" in text:
                        self.found.append((part, text[:200]))
            time.sleep(0.005)

    def stop(self):
        self.busy = False
        self.thread.join()
        assert self.found == [], self.found
        return self.looks


class Reader:
    """A program that reads both files all the time, through `current`, as one step."""

    def __init__(self, own):
        self.own, self.busy, self.reads, self.pairs, self.wrong, self.missing = pathlib.Path(own), True, 0, set(), 0, 0
        self.two_steps = 0
        self.thread = threading.Thread(target=self.look, daemon=True)
        self.thread.start()

    def look(self):
        belongs = {}
        while self.busy:
            try:
                fd = os.open(self.own / "current", os.O_RDONLY)
                try:
                    files = []
                    for n in ("fullchain.pem", "privkey.pem"):
                        f = os.open(n, os.O_RDONLY, dir_fd=fd)
                        files.append(os.read(f, 100_000))
                        os.close(f)
                finally:
                    os.close(fd)
                # A simple program opens the two names one after the other.
                simple = ((self.own / "fullchain.pem").read_bytes(), (self.own / "privkey.pem").read_bytes())
            except OSError:
                self.missing += 1
                continue
            self.reads += 1
            for pair, is_simple in ((tuple(files), False), (simple, True)):
                if pair not in belongs:
                    chain = subprocess.run(["openssl", "x509", "-noout", "-pubkey"], input=pair[0], capture_output=True).stdout
                    key = subprocess.run(["openssl", "pkey", "-pubout"], input=pair[1], capture_output=True).stdout
                    belongs[pair] = chain == key and chain != b""
                if is_simple:
                    self.two_steps += not belongs[pair]
                else:
                    self.wrong += not belongs[pair]
                    self.pairs.add(pair)

    def stop(self):
        self.busy = False
        self.thread.join()
