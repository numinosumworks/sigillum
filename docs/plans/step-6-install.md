# Step 6: Install, upgrade, rollback, uninstall

**Goal:** all four work on a clean machine for each processor, also after a broken upgrade, and no certificate or key is lost on the way.

## Decisions

- **Copied from Nekyia,** commit 3031ece: `install.sh`, the form of a signed release, the upgrade that goes back by itself, and the tools that make releases. Each file names its origin.
- **Nothing from a release runs before its signature and checksum are checked.** The public key is empty until the owner makes the real one, so nobody can install anything yet. Tests use a throwaway key in a copy of the source.
- **The service has no right of an administrator,** opens no port and can change only its own folder.
- **The service cannot walk through the folder of another program,** such as `/etc/nekyia/certificates`. `deliver` runs as root, makes `sigillum-NUMBER` folders there, and lets systemd mount only those for the service.
- **After an upgrade that fails,** the version before comes back, and what Sigillum knows stays. The copy from before the upgrade is used only when the old version cannot read the data any more.
- **`uninstall` keeps certificates, keys and names.** `--with-data` deletes them. The files that programs got always stay, because those programs still use them.

## Tasks, each with failing tests first

1. The tools that make releases, with three that are broken on purpose: one destroys data and ends, one never answers, one forgets its certificates.
2. `install.sh` and `install`, with damaged and foreign files that must be refused.
3. `upgrade` and `rollback`, also when one is cut off in the middle.
4. `uninstall`, after which the machine is as before.
5. An agent that tries to read the keys of Nekyia, before and after all this.

## End check

`tests/install.py` on Debian 12 and 13 and Ubuntu 24.04 and 26.04 in containers, and on GitHub's own machines, for x86-64 and arm64.
