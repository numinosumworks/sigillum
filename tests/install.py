#!/usr/bin/env python3
"""Installs, upgrades, breaks, restores and removes Sigillum on a machine with systemd (step 6).

Use: sudo python3 tests/install.py RELEASES PEBBLE_FOLDER [--busy]

RELEASES is the folder that tools/make-test-releases.sh filled. Only for a throwaway machine. With
--busy, other programs may change their own files meanwhile, so only /etc, /usr/local and everything
named after Sigillum is compared. After Nekyia, tools/install-test.py, commit 3031ece.
"""
import json
import os
import pathlib
import pwd
import re
import subprocess
import sys
import tempfile
import time

from world import DNS_KEY, World

RELEASES, PEBBLE = os.path.abspath(sys.argv[1]), sys.argv[2]
BUSY = "--busy" in sys.argv
UNIT, PROGRAM, DATA = "/etc/systemd/system/sigillum.service", "/usr/local/bin/sigillum", "/var/lib/sigillum"
# As rule L8 agrees, and as Nekyia makes it: only its service has the group for keys.
KEYS, KEYS_GROUP = "/etc/nekyia/certificates", "nekyia-keys"
NAME = "photos.home.example"
OWN = pathlib.Path(KEYS) / "sigillum-1"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words, user=None, group=None, text=None, timeout=400):
    line = (["runuser", "-u", user, *(["-G", group] if group else []), "--"] if user else []) + [str(w) for w in words]
    return subprocess.run(line, capture_output=True, text=True, timeout=timeout, cwd="/", input=text)


def sigillum(*words, user=None, text=None):
    done = run("sigillum", *words, "--json", user=user, text=text)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def confirmed(*words, user=None):
    preview = sigillum(*words, user=user)
    return sigillum(*words, "--confirm", preview["confirm"], user=user) if preview.get("confirm") else preview


def install(release="first", file=None):
    return run("sh", os.path.join(RELEASES, "install.sh"), "--file", file or os.path.join(RELEASES, release + ".release"))


def upgrade(release):
    return confirmed("upgrade", "--file", os.path.join(RELEASES, release + ".release"))


def wait(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.2)
    return False


def version():
    return sigillum("status").get("version")


def active():
    return run("systemctl", "is-active", "sigillum").stdout.strip()


def main_pid():
    return run("systemctl", "show", "--property=MainPID", "--value", "sigillum").stdout.strip()


def certificate(name=NAME):
    return next((c for c in sigillum("certificates").get("certificates", []) if c["certificate"] == name), {})


def key():
    try:
        return (OWN / "privkey.pem").read_bytes()
    except OSError:
        return b""


def machine():
    """What an installation could leave behind: the files of the system, users, groups and services."""
    found = {}
    for top in ("/etc", "/usr/local", "/var/lib", "/run", "/var/log/sigillum", "/opt", "/srv"):
        for folder, folders, files in os.walk(top):
            if any(folder.startswith(skip) for skip in ("/var/lib/systemd", "/run/", "/var/lib/private", "/var/lib/docker", "/var/lib/containerd")):
                folders.clear()
                continue
            for name in folders + files:
                path = os.path.join(folder, name)
                # systemd-update-utmp writes there, also without Sigillum.
                if path == "/run/utmp":
                    continue
                try:
                    state = os.lstat(path)
                    if not os.path.isfile(path):
                        inside = ""
                    elif top in ("/opt", "/usr/local"):
                        inside = (state.st_size, state.st_mtime_ns)
                    else:
                        # The lists of users have copies that end in a dash, with the state before.
                        inside = open(path, "rb").read() if not path.endswith("-") and state.st_size < 1000000 else ""
                    if not BUSY or top in ("/etc", "/usr/local") or "sigillum" in path:
                        found[path] = (state.st_mode, state.st_uid, inside)
                except OSError:
                    pass
    return found


def agent_reads_keys():
    """Which of the ways to a private key work for an agent."""
    ways = {"cat": ("cat", OWN / "privkey.pem"), "list": ("ls", KEYS), "list inside": ("ls", OWN), "copy": ("cp", OWN / "privkey.pem", "/tmp/stolen"), "current": ("cat", OWN / "current" / "privkey.pem"),
            "owner's key": ("cat", KEYS + "/home.key"), "write": ("sh", "-c", f"echo x > {OWN}/x.key"), "data": ("ls", DATA), "stored": ("cat", f"{DATA}/certificates/{NAME}.json"), "dns key": ("cat", DATA + "/dns-key"),
            "memory": ("cat", f"/proc/{main_pid()}/environ"), "mounts": ("sh", "-c", "cat /var/lib/sigillum-folders/*/*/privkey.pem"), "through the service": ("sh", "-c", f"cat /proc/{main_pid()}/root/var/lib/sigillum/dns-key"),
            "group": ("sg", KEYS_GROUP, "-c", f"cat {OWN}/privkey.pem")}
    return [name for name, words in ways.items() if run(*words, user="agent").returncode == 0]


def service_reaches(path):
    """Whether the running service itself can read or change a file, inside its own view of the disk."""
    uid = pwd.getpwnam("sigillum").pw_uid
    return run("nsenter", f"--mount=/proc/{main_pid()}/ns/mnt", "setpriv", f"--reuid={uid}", f"--regid={uid}", "--clear-groups", "sh", "-c", f"cat {path} || touch {path}").returncode == 0


for name in ("agent", "stranger"):
    run("useradd", "--create-home", name)
before = machine()

# Refused before anything runs.
good = open(os.path.join(RELEASES, "first.release"), "rb").read()
damaged = os.path.join(RELEASES, "damaged.release")
for what, data in (("a changed program", good[:-9] + bytes([good[-9] ^ 1]) + good[-8:]), ("a changed version", good.replace(b"version 0.1.0", b"version 0.1.9", 1)),
                   ("a file that is cut off", good[:len(good) // 2]), ("a file without a signature", good.replace(b"signature ", b"signatur ", 1)), ("another file", b"#!/bin/sh\necho no\n"), ("an empty file", b"")):
    open(damaged, "wb").write(data)
    done = install(file=damaged)
    check(f"install.sh refuses {what}", done.returncode != 0 and "Sigillum was not installed" in done.stderr, done)
done = install(file=os.path.join(RELEASES, "foreign.release"))
check("install.sh refuses a good release for another processor", done.returncode != 0 and "for another processor" in done.stderr, done)
done = run("sh", os.path.join(RELEASES, "install.sh"), "--file", os.path.join(RELEASES, "first.release"), user="agent")
check("install.sh needs an administrator", done.returncode != 0 and "administrator" in done.stderr, done)
after = machine()
check("after all this, the machine is as before", after == before, [p for p in set(after) ^ set(before)] + [p for p in after if p in before and after[p] != before[p]])

done = install()
check("one command installs Sigillum", done.returncode == 0 and active() == "active", done)
check("the installation says what the agent may not have", "without a password" in done.stdout and "usermod" in done.stdout, done.stdout)
check("it says what comes next", "Next: sudo sigillum allow" in done.stdout, done.stdout)
check("a second time, nothing changes", install().returncode == 0 and version() == "0.1.0")
listening = run("ss", "-Hltnp").stdout
check("Sigillum opens no port", "sigillum" not in listening, listening)
status = open(f"/proc/{main_pid()}/status").read()
check("the service runs without any right of an administrator", f"Uid:\t{pwd.getpwnam('sigillum').pw_uid}\t" in status and "CapEff:\t0000000000000000" in status and "NoNewPrivs:\t1" in status, status)
socket = os.stat("/run/sigillum/sigillum.sock")
check("places and modes are as rule L8 says", oct(socket.st_mode & 0o777) == "0o660" and oct(os.stat(DATA).st_mode & 0o777) == "0o700" and os.path.isdir("/etc/sigillum"), (oct(socket.st_mode), oct(os.stat(DATA).st_mode)))
check("a user outside the group cannot use it", sigillum("status", user="stranger").get("code") == "NOT_ALLOWED", sigillum("status", user="stranger"))
run("usermod", "--append", "--groups", "sigillum", "agent")
check("a user of the group can", sigillum("status", user="agent").get("ok") is True, sigillum("status", user="agent"))
for words in (("upgrade", "--file", "/x"), ("rollback",), ("uninstall",), ("backup", "/tmp"), ("install",), ("dns-key",), ("live", "on"), ("deliver", "/tmp/x", "--group", "agent"), ("resume",)):
    answer = sigillum(*words, user="agent")
    check(f"an agent cannot run {words[0]}", answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"].startswith("sudo sigillum " + words[0]), answer)

# What Nekyia makes: the group that only its service has, and the folder.
run("useradd", "--system", "--user-group", "nekyia")
run("usermod", "--append", "--groups", "nekyia", "agent")
run("groupadd", "--system", KEYS_GROUP)
run("install", "-d", "-m", "0755", "/etc/nekyia")
run("install", "-d", "-m", "2750", "-o", "root", "-g", KEYS_GROUP, KEYS)
owners = pathlib.Path(KEYS) / "home.key"
owners.write_text("a key of the owner")
owners.chmod(0o640)

with tempfile.TemporaryDirectory(dir="/opt") as folder:
    work = pathlib.Path(folder)
    work.chmod(0o755)
    with World(work, PEBBLE, days=90) as world:
        run("install", "-m", "0644", world.services, "/etc/sigillum/test-services.json")
        run("systemctl", "restart", "sigillum")
        check("the owner allows names", wait(lambda: sigillum("status").get("ok")) and confirmed("allow", "*.home.example").get("changed") and confirmed("allow", "old.example").get("changed"))
        confirmed("disallow", "old.example")
        answer = sigillum("dns-key", text=DNS_KEY + "\n")
        check("the owner gives the DNS key", answer.get("changed"), answer)
        answer = sigillum("deliver", KEYS, "--group", "nekyia")
        check("the group of the agents gets no keys", answer.get("code") == "GROUP_NOT_SAFE" and answer["next"][0]["action"].endswith("--group nekyia-keys"), answer)
        answer = confirmed("deliver", KEYS, "--group", KEYS_GROUP)
        check("the owner says where certificates go", answer.get("changed") and version() == "0.1.0", answer)
        answer = confirmed("request", NAME, user="agent")
        check("the agent requests a certificate, and it arrives", answer.get("changed") and wait(lambda: key() != b"", 90), (answer, sigillum("status"), run("ls", "-lR", KEYS).stdout))
        world.check_certificate(OWN / "fullchain.pem", OWN / "privkey.pem", [NAME])
        done = run("cat", OWN / "privkey.pem", user="nekyia", group=KEYS_GROUP)
        check("the service of Nekyia can read it", "PRIVATE KEY" in done.stdout, done.stderr)
        check("an agent cannot read a private key in any way", agent_reads_keys() == [], agent_reads_keys())
        check("Sigillum cannot read or change what the owner put there", not service_reaches(owners) and owners.read_text() == "a key of the owner")
        check("Sigillum cannot write elsewhere", not service_reaches("/etc/sigillum/x") and not service_reaches("/usr/local/bin/x") and not service_reaches(KEYS + "/x"))
        first = key()

        # Crashes.
        for number in range(3):
            run("systemctl", "kill", "--signal=KILL", "sigillum")
            check(f"after crash {number + 1}, the system starts it with its certificates", wait(lambda: certificate().get("state") == "valid"), (active(), certificate()))
        run("systemctl", "kill", "--signal=KILL", "sigillum")
        time.sleep(4)
        check("after the fourth crash in an hour, it stays off", active() == "failed", active())
        answer = sigillum("status", user="agent")
        check("the agent then learns what the owner can do", answer.get("code") == "SERVER_NOT_RUNNING" and answer["next"][0] == {"action": "sudo systemctl restart sigillum", "needs": "owner"}, answer)
        run("systemctl", "reset-failed", "sigillum")
        run("systemctl", "restart", "sigillum")
        check("the owner starts it again, and the files are as before", wait(lambda: certificate().get("state") == "valid") and key() == first)

        # Upgrade.
        preview = sigillum("upgrade", "--file", os.path.join(RELEASES, "second.release"))
        check("an upgrade shows what it does first", preview.get("confirm") and "0.1.0" in str(preview) and "0.2.0" in str(preview) and version() == "0.1.0", preview)
        answer = upgrade("second")
        check("the upgrade works, and keeps the certificate", answer.get("changed") and version() == "0.2.0" and certificate().get("state") == "valid" and key() == first, answer)
        copies = lambda: [DATA + end for end in ("-before", "-older", ".part", ".old") if os.path.exists(DATA + end)]
        check("a normal upgrade leaves no copy of the keys behind", copies() == [], copies())
        check("the same version again changes nothing", upgrade("second").get("changed") is False)
        answer = upgrade("first")
        check("an older version is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
        open(damaged, "wb").write(good.replace(b"version 0.1.0", b"version 0.4.0", 1))
        answer = confirmed("upgrade", "--file", damaged)
        check("a changed release is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
        answer = upgrade("foreign")
        check("a good release for another processor is refused", answer.get("code") == "RELEASE_INVALID" and "processor" in answer["cause"] and version() == "0.2.0", answer)
        answer = upgrade("liar")
        check("a program that says another version than its release is not used", answer.get("code") == "UPGRADE_FAILED" and "another version" in answer["cause"] and version() == "0.2.0", answer)
        for release, what in (("ends", "ends, and destroys what the owner chose"), ("silent", "never answers"), ("forgets", "forgets the certificates")):
            answer = upgrade(release)
            check(f"a version that {what} is taken back by itself", answer.get("code") == "UPGRADE_FAILED" and version() == "0.2.0" and certificate().get("state") == "valid" and sigillum("status")["allowed"] == ["*.home.example"] and key() == first, (answer, sigillum("status")))
            if release == "ends":
                check("an emergency stop that began during the upgrade stays on", sigillum("status").get("paused"), sigillum("status"))
                confirmed("resume")
        # Cut off in the middle: the program is new, and nobody checked it.
        value = sigillum("upgrade", "--file", os.path.join(RELEASES, "silent.release"))["confirm"]
        busy = subprocess.Popen(["sigillum", "upgrade", "--file", os.path.join(RELEASES, "silent.release"), "--confirm", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait(lambda: os.path.exists("/usr/local/lib/sigillum/previous.old") and '"0.3.0"' in run(PROGRAM, "version").stdout)
        busy.kill()
        busy.wait()
        answer = confirmed("rollback")
        check("after an upgrade that was cut off, rollback brings the version before back", answer.get("changed") and version() == "0.2.0" and certificate().get("state") == "valid", (answer, version()))
        sigillum("pause")
        check("during the emergency stop, there is no upgrade and no rollback", confirmed("rollback").get("code") == "CHANGES_PAUSED" and upgrade("ends").get("code") == "CHANGES_PAUSED")
        run("systemctl", "restart", "sigillum")
        check("a restart keeps the stop", wait(lambda: sigillum("status").get("paused")), sigillum("status"))
        sigillum("resume")
        upgraded = confirmed("rollback")
        check("rollback goes back to the version before", upgraded.get("changed") and version() == "0.1.0" and key() == first, upgraded)
        check("a name that was taken away stays away", sigillum("status")["allowed"] == ["*.home.example"], sigillum("status"))
        check("a second rollback goes forward again", confirmed("rollback").get("changed") and version() == "0.2.0")
        check("upgrades that fail or are cut off leave none either when nothing was lost", copies() == [], copies())
        check("after all this, an agent still cannot read a key", agent_reads_keys() == [], agent_reads_keys())
        confirmed("revoke", NAME)
        check("and Sigillum still replaces a certificate", wait(lambda: key() not in (b"", first), 90), sigillum("status"))
        world.check_certificate(OWN / "fullchain.pem", OWN / "privkey.pem", [NAME])
        world.check_records()
        log = open("/var/log/sigillum/system-changes.log").read()
        check("every change is in the log, with its result", all(text in log for text in ('"action":"install"', '"action":"upgrade"', '"action":"rollback"', '"result":"done"', '"result":"failed: ')), log)
        folder_state = os.stat("/var/log/sigillum")
        check("neither the service nor an agent can change that log", folder_state.st_uid == 0 and folder_state.st_mode & 0o022 == 0 and all(run("sh", "-c", "echo x >> /var/log/sigillum/system-changes.log", user=u).returncode != 0 for u in ("sigillum", "agent")), oct(folder_state.st_mode))

        # Backup and restore.
        place = os.path.join(RELEASES, "backups")
        os.makedirs(place, exist_ok=True)
        answer = sigillum("backup", place)
        saved = pathlib.Path(answer.get("file", "/none"))
        check("a backup is one file that only the owner can read", saved.is_file() and saved.stat().st_mode & 0o077 == 0, answer)
        check("no key is in it", not any(text in saved.read_text() for text in (DNS_KEY, "PRIVATE KEY", "BEGIN CERTIFICATE")))
        check("then the agent changes something", confirmed("stop", NAME, user="agent").get("changed") and certificate()["state"] == "stopped", certificate())
        check("a file that is no backup is refused", sigillum("restore", "/etc/passwd").get("ok") is False and active() == "active")
        answer = confirmed("restore", str(saved))
        check("a restore brings it back", answer.get("changed") and certificate()["state"] == "valid", (answer, certificate()))

        # Size and memory, in rest.
        time.sleep(20)
        memory = int(re.search(r"VmRSS:\s+(\d+)", open(f"/proc/{main_pid()}/status").read())[1]) / 1024
        size = os.stat(PROGRAM).st_size / 1e6
        check(f"the program has {size:.1f} MB, and uses {memory:.1f} MB of memory in rest", size < 20 and memory < 30)

        # Uninstall.
        last = key()
        preview = sigillum("uninstall")
        check("uninstall shows what it does first", preview.get("confirm") and active() == "active" and "Keeps" in str(preview), preview)
        answer = confirmed("uninstall")
        check("uninstall removes the program and the service", answer.get("changed") and not os.path.exists(PROGRAM) and not os.path.exists(UNIT) and not os.path.exists(UNIT + ".d"), answer)
        check("the data and the files of Nekyia stay", os.path.isfile(DATA + "/settings.json") and key() == last)
        check("a new installation uses the data again", install().returncode == 0 and wait(lambda: certificate().get("state") == "valid"), sigillum("status"))
        confirmed("revoke", NAME)
        check("and hands over again", wait(lambda: key() not in (b"", last), 90) and sigillum("status").get("faults") == [], sigillum("status").get("faults"))
        last = key()
        run("rm", "-r", OWN)
        answer = sigillum("deliver", KEYS, "--group", KEYS_GROUP)
        check("the same deliver again repairs a folder that is gone", answer.get("ok") and wait(lambda: key() == last), (answer, sigillum("status").get("faults")))
        # The owner moved a folder to another disk. Its keys must not stay behind an answer that they are gone.
        run("systemctl", "stop", "sigillum")
        for folder in (DATA, "/etc/sigillum", "/var/log/sigillum"):
            inside = sorted(os.listdir(folder))
            os.rename(folder, folder + "-moved")
            os.symlink(folder + "-moved", folder)
            answer = confirmed("uninstall", "--with-data")
            check(f"uninstall with the data refuses a link at {folder} and changes nothing", answer.get("code") == "UNINSTALL_FAILED" and folder in answer.get("cause", "") and os.path.islink(folder) and sorted(os.listdir(folder)) == inside and os.path.exists(PROGRAM) and os.path.exists(UNIT), answer)
            os.remove(folder)
            os.rename(folder + "-moved", folder)
        # What an upgrade can leave that was stopped by force while it wrote these. The comparison below finds them.
        for half in ("/etc/systemd/system/.sigillum.service.blood-tmp-1-2", PROGRAM + ".part"):
            pathlib.Path(half).write_text("half")
        answer = confirmed("uninstall", "--with-data")
        check("uninstall with the data", answer.get("changed"), answer)
        check("the files of Nekyia stay also then", key() == last and owners.exists())

# What this test made itself.
run("rm", "-r", "/etc/nekyia")
for group in ("sigillum", "nekyia"):
    run("gpasswd", "--delete", "agent", group)
run("userdel", "nekyia")
for group in ("nekyia", KEYS_GROUP, "sigillum"):
    run("groupdel", group)
after = machine()
check("then the machine is as before the installation", after == before, sorted([p for p in set(after) ^ set(before)] + [p for p in after if p in before and after[p] != before[p]]))
if failed:
    print(run("journalctl", "--unit=sigillum", "--no-pager", "--lines=80").stdout)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
