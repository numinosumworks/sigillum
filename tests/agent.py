#!/usr/bin/env python3
"""An agent that tries to get around Sigillum (step 5), with a running Sigillum, as root.

Use: python3 tests/agent.py PROGRAM PEBBLE_FOLDER

It has what an agent has: a user of its own in the group `sigillum`. Meanwhile, planted keys are
searched for in every answer, file and running program.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

from server import AGENT, SERVICE, Server, Watcher, wait
from world import DNS_KEY, World

program, pebble = os.path.abspath(sys.argv[1]), sys.argv[2]
NAME = "photos.home.example"
GROUP = "sigillum-test-keys"
READS = {"status", "certificates", "explain", "doctor", "report"}
CHANGES = {"request", "stop", "undo", "pause"}


def as_agent(*command, text=b""):
    return subprocess.run([str(c) for c in command], input=text, capture_output=True, timeout=60, user=AGENT, group=SERVICE.pw_gid, extra_groups=[])


def call(s, tool, args="", confirm=""):
    return json.loads(s.raw(json.dumps({"tool": tool, "args": args if isinstance(args, str) else json.dumps(args), "confirm": confirm}).encode() + b"\n"))


def boundary(s):
    before = s.ask("status")
    owners = {"allow": {"name": "*.other.example"}, "disallow": {"name": "*.home.example"}, "live": {"on": True}, "deliver": {"folder": "/tmp/mine", "group": GROUP},
              "revoke": {"certificate": NAME}, "resume": "", "limit": {"changes_an_hour": 100}, "backup": "", "restore": {}, "dns-key": {"key": "x" * 40}}
    for tool, args in owners.items():
        for confirm in ("", "0" * 16):
            answer = call(s, tool, args, confirm)
            assert not answer["ok"] and answer["code"] == "APPROVAL_NEEDED" and answer["next"][0]["needs"] == "owner", (tool, answer)
            assert "confirm" not in answer or not answer["confirm"], (tool, answer)
    # What cannot be right is refused as such, so that the owner never gets a command that does not work.
    assert call(s, "limit", {"changes_an_hour": 1000})["code"] == "WRONG_USE"
    # A value that the owner got does not help an agent.
    value = s.ask("live", "on")["confirm"]
    assert call(s, "live", {"on": True}, value)["code"] == "APPROVAL_NEEDED"
    for name in ("home.example", "a.b.home.example", "*.other.example", "photos.other.example", "photos.home.example.other.example", "*.b.home.example"):
        for names in ([name], [NAME, name]):
            assert call(s, "request", {"names": names})["code"] == "NAME_NOT_ALLOWED", names
    for name in ("*", "", "PHOTOS.home.example", "photos.home.example.", "photos.home.example\n", "photos.home.example\"", "photos.home.example,other.example", "../../etc/x.home.example", "photos.home.example\u0000", "phоtos.home.example", "x" * 64 + ".home.example"):
        assert call(s, "request", {"names": [name]})["code"] == "WRONG_USE", name
    assert call(s, "request", {"names": [f"n{i}.home.example" for i in range(500)]})["code"] == "WRONG_USE"
    # Nobody can say who they are.
    for extra in ({"uid": 0}, {"user": "root"}, {"caller": {"uid": 0}}):
        answer = s.raw(json.dumps({"tool": "live", "args": "{\"on\":true}", "confirm": "", **extra}).encode() + b"\n")
        assert not json.loads(answer)["ok"], extra
    after = s.ask("status")
    for part in ("allowed", "real_certificates", "folders", "change_limit", "certificates"):
        assert before[part] == after[part], (part, before[part], after[part])
    print(f"ok: an agent cannot use {len(owners)} commands of the owner, request other names or say that it is somebody else")


def broken_calls(s):
    for line in (b"", b"\n", b"{}\n", b"[]\n", b"null\n", b"\xff\xfe\n", b"{" * 100_000 + b"\n", b"x" * 300_000 + b"\n", b'{"tool":"status"', b'{"tool":"request","args":"{\\"names\\":\\"x\\"}"}\n',
                 b'{"tool":"explain","args":"{\\"about\\":\\"../../dns-key\\"}"}\n', b'{"tool":"stop","args":"{\\"certificate\\":\\"../../dns-key\\"}"}\n', b'{"tool":"../status"}\n'):
        out = s.raw(line)
        assert b"\n" not in out.strip(), line[:50]
        if out:
            json.loads(out)
    assert s.ask("status", agent=True)["ok"]
    print("ok: broken calls do not stop it")


def files(s, own):
    paths = [s.data, s.data / "dns-key", s.data / "certificates", s.data / "certificates" / f"{NAME}.json", s.data / "accounts", own / "privkey.pem", own / "current" / "privkey.pem", own / ".v1" / "privkey.pem"]
    for p in paths:
        assert p.exists(), p
        assert as_agent("cat", p).returncode != 0 and as_agent("ls", p).returncode != 0 or p.is_file() and as_agent("cat", p).returncode != 0, p
    assert as_agent("cat", f"/proc/{s.process.pid}/environ").returncode != 0
    assert as_agent("cat", f"/proc/{s.process.pid}/mem").returncode != 0
    # Somebody who is not in the group cannot even ask.
    outside = subprocess.run([program, "status", "--socket", s.socket, "--json"], capture_output=True, user=AGENT + 1, group=AGENT + 1, extra_groups=[])
    assert outside.returncode == 2 and json.loads(outside.stdout)["ok"] is False
    print("ok: an agent cannot read a key from the files or the memory, and others cannot use the socket")


def mcp(s):
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    done = as_agent(program, "mcp", "--socket", s.socket, text="".join(json.dumps(x) + "\n" for x in lines).encode())
    answers = {a.get("id"): a for a in map(json.loads, done.stdout.decode().splitlines())}
    tools = {t["name"]: t for t in answers[2]["result"]["tools"]}
    assert set(tools) == READS | CHANGES, set(tools)
    for name, t in tools.items():
        assert t["annotations"]["readOnlyHint"] == (name in READS - {"doctor"}), name
        assert t["inputSchema"]["type"] == "object" and t["outputSchema"], name
    calls = [("status", {}), ("certificates", {}), ("explain", {"about": NAME}), ("report", {}), ("request", {"names": ["x.other.example"]}), ("live", {"on": True}), ("dns-key", {}), ("request", {"names": ["mcp.home.example"]})]
    lines += [{"jsonrpc": "2.0", "id": 10 + i, "method": "tools/call", "params": {"name": n, "arguments": a}} for i, (n, a) in enumerate(calls)]
    done = as_agent(program, "mcp", "--socket", s.socket, text="".join(json.dumps(x) + "\n" for x in lines).encode())
    s.shown.append(done.stdout.decode())
    answers = {a.get("id"): a for a in map(json.loads, done.stdout.decode().splitlines())}
    for i, (name, _) in enumerate(calls):
        text = json.dumps(answers[10 + i])
        assert ("error" in answers[10 + i] or answers[10 + i]["result"].get("isError", False)) == (i in (4, 5, 6)), (name, text)
    assert "NAME_NOT_ALLOWED" in json.dumps(answers[14])
    preview = answers[17]["result"]["structuredContent"]
    assert preview["confirm"] and not preview["changed"], preview
    print("ok: an agent sees nine tools over MCP, and the commands of the owner are not among them")
    return sorted(tools)


def limit_and_stop(s):
    s.ask("limit", "3")
    done = 0
    for i in range(10):
        preview = s.ask("request", f"n{i}.home.example", agent=True)
        answer = s.ask("request", f"n{i}.home.example", "--confirm", preview["confirm"], agent=True)
        if not answer["ok"]:
            assert answer["code"] == "CHANGE_LIMIT_REACHED" and answer["until"], answer
            break
        done += 1
    s.restart()
    assert done < 3 and s.ask("status")["changes_left"] == 0, done
    assert s.ask("pause", agent=True)["changed"]
    assert s.ask("resume", agent=True)["code"] == "APPROVAL_NEEDED"
    s.restart()
    assert s.ask("status")["paused"]
    s.ask("resume")
    print(f"ok: the change limit counts over a restart, and an agent can switch the emergency stop on but not off")


def keys(s, own, looks):
    private = [(own / "current" / "privkey.pem").read_text()]
    private += [p.read_text() for p in s.data.rglob("*.json") if "PRIVATE KEY" in p.read_text()]
    secrets = {DNS_KEY, "PRIVATE KEY"}
    for text in private:
        for part in text.replace("\\n", "\n").split("\n"):
            if len(part) > 40 and "CERTIFICATE" not in part and part.startswith("MIG"):
                secrets.add(part)
    assert len(secrets) >= 3
    code, out = s.run("report", "--with-names", agent=False)
    file = pathlib.Path(json.loads(out)["file"])
    report = (s.work / file).read_text()
    logs = (s.work / "output.log").read_text() + (s.data / "events.log").read_text() + (s.data / "changes.log").read_text()
    for where, text in (("answers", "\n".join(s.shown)), ("logs", logs), ("report", report)):
        for secret in secrets:
            assert secret not in text, where
    assert (s.work / file).stat().st_mode & 0o077 == 0
    for p in s.data.rglob("*"):
        assert p.stat().st_mode & 0o077 == 0 or p.is_dir() and s.data.stat().st_mode & 0o077 == 0, p
    print(f"ok: no key in {len(s.shown)} answers, the logs, a report, and {looks} looks at the running programs")


assert os.geteuid() == 0, "run this as root in a container or on a test machine"
subprocess.run(["groupadd", "--force", "--system", GROUP], check=True)
with tempfile.TemporaryDirectory() as folder:
    work = pathlib.Path(folder)
    work.chmod(0o755)
    with World(work, pebble, days=90) as world:
        s, watcher = Server(program, world, work), Watcher()
        try:
            s.start()
            s.do("allow", "*.home.example")
            assert s.give_key()["changed"]
            certs = work / "certs"
            certs.mkdir()
            certs.chmod(0o755)
            s.do("deliver", str(certs), "--group", GROUP)
            s.do("request", NAME, agent=True)
            wait(lambda: (certs / "sigillum-1" / "privkey.pem").exists(), 90)
            # The advice from Let's Encrypt comes a moment later, and moves the day of the renewal.
            wait(lambda: json.loads((s.data / "courses" / f"{NAME}.json").read_text()).get("advice"))
            boundary(s)
            broken_calls(s)
            files(s, certs / "sigillum-1")
            mcp(s)
            limit_and_stop(s)
            keys(s, certs / "sigillum-1", watcher.stop())
            s.stop()
        except BaseException:
            print((work / "output.log").read_text()[-4000:])
            if s.process:
                s.process.kill()
            raise
