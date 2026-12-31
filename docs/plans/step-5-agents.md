# Step 5: Agent interface

**Goal:** an agent does the daily work, and cannot request another name, see a key, turn on real certificates or lift the stop.

## Decisions

- **Copied from Nekyia:** the socket, the two steps with a value to confirm, the log of changes, the change limit, the emergency stop, the commands and MCP. Each file names its origin.
- **Who the owner is** comes only from the user number that Linux reports for the connection. It must be 0.
- **Nine tools for agents:** `status`, `certificates`, `explain`, `doctor`, `report`, `request`, `stop`, `undo` and `pause`.
- **For the owner:** `allow`, `disallow`, `dns-key`, `live`, `deliver`, `revoke`, `resume`, `limit`, `backup` and `restore`, and in step 6 `install`, `upgrade`, `rollback` and `uninstall`.
- **The DNS key** is typed without being shown, tested with a record that is removed again, and then stored. It is in no answer.
- **`undo`** takes back the last `request` or `stop`, up to 20 of them. What the owner chose is not undone by agents.
- **`backup`** has what the owner chose, what was requested and the weekly count, and no key and no certificate. After a restore on another server, Sigillum gets new certificates. This keeps private keys out of a file that people copy around.
- **`deliver` refuses a group with an agent or a person in it** (rules S7 and L8), and `doctor` reports somebody who joins it later.

## Tasks, each with failing tests first

1. The engine for changes, with `request`, `stop`, `undo` and the owner's commands.
2. Answers for `status`, `certificates`, `explain`, `doctor` and `report`.
3. The socket, the commands and MCP.
4. An agent that tries to break out, with planted keys that are searched for everywhere.

## End check

`blood test`, and `python3 tests/server.py` and `python3 tests/agent.py` on x86-64 and arm64.
