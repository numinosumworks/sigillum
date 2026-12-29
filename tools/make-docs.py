#!/usr/bin/env python3
"""Writes docs/tools.md from what the program itself says about its tools.

From Nekyia, tools/make-docs.py, commit 3031ece.

Use: python3 tools/make-docs.py PROGRAM [--check]

With --check, it changes nothing and fails when the file is not up to date.
"""
import json
import pathlib
import subprocess
import sys

FILE = pathlib.Path(__file__).parent.parent / "docs" / "tools.md"
OWNER = {
    "allow": "Allows a name, such as `*.home.example`. Shows a preview first",
    "disallow": "Takes a name away. Its certificates are not renewed any more. Shows a preview first",
    "dns-key": "Asks for the key for the DNS without showing it, tries it, and stores it",
    "live": "Turns real certificates on or off. Before that, every certificate is a test. Shows a preview first",
    "deliver": "Hands certificates to a program, through a folder and a group that only its service has. Shows a preview first",
    "revoke": "Declares a certificate invalid and gets a new one. Cannot be undone. Shows a preview first",
    "resume": "Ends the emergency stop",
    "limit": "Sets how many changes agents can make in an hour",
    "install": "Makes Sigillum a service of the system. `install.sh` runs this",
    "upgrade": "Changes to the version in a signed release file, and back by itself when that one is not healthy. Shows a preview first",
    "rollback": "Goes back to the version before. Shows a preview first",
    "backup": "Saves names, requests and settings in a new file inside FOLDER, without keys and certificates",
    "restore": "Puts such a backup back. Shows a preview first",
    "uninstall": "Removes Sigillum. Certificates and keys stay without `--with-data`. Shows a preview first",
}


def usage(program, name):
    """The program says how a command is used when it is used wrongly."""
    done = subprocess.run([program, name, "--no-such-option"], capture_output=True, text=True)
    text = json.loads(done.stdout)["cause"]
    assert text.startswith("Use: "), text
    return text[5:].split(" [--socket")[0].split(" [--json")[0]


def tools(program):
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "docs", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    done = subprocess.run([program, "mcp"], input="".join(json.dumps(m) + "\n" for m in messages), capture_output=True, text=True, timeout=30)
    return next(m["result"]["tools"] for m in map(json.loads, done.stdout.splitlines()) if m.get("id") == 2)


def text(program):
    lines = ["# Tools", "", "Made by `tools/make-docs.py` from the program. Do not change it by hand.", "",
             "Agents use the nine tools over MCP, with `sigillum mcp`, or as commands. With `--json`, a command answers with the same JSON as the tool. What each error code means is in [errors.md](errors.md).", "",
             "Changes happen in two steps: the first call shows what will happen and gives a value `confirm`. The same call with that value makes the change. Of the tools for agents, only `pause` works at once.", "", "## For agents", ""]
    for tool in tools(program):
        lines += [f"### `{tool['name']}`", "", tool["description"], "", "```text", usage(program, tool["name"]), "```", ""]
        fields = tool["inputSchema"].get("properties", {})
        if fields:
            lines += ["| Argument over MCP | Meaning |", "|---|---|"]
            needed = tool["inputSchema"].get("required", [])
            lines += [f"| `{name}`{' (needed)' if name in needed else ''} | {field.get('description', '')} |" for name, field in fields.items()] + [""]
    lines += ["## For the owner", "", "These need `sudo`, and no agent can use them. They are not in the list over MCP.", "", "| Command | What it does |", "|---|---|"]
    for name, what in OWNER.items():
        command = usage(program, name).replace("|", "\\|")
        lines.append(f"| `{command}` | {what} |")
    return "\n".join(lines) + "\n"


new = text(sys.argv[1])
if "--check" in sys.argv:
    if not FILE.exists() or FILE.read_text() != new:
        sys.exit("docs/tools.md is not up to date. Run: python3 tools/make-docs.py target/sigillum")
    print("ok: docs/tools.md is up to date")
else:
    FILE.write_text(new)
