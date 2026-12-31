# Error codes

Every answer that is not `ok` has a fixed code, a plain cause and what to do next. Faults in `status`, `explain` and `doctor` use the same codes. Codes that other works of Numinosum Works also have mean the same there.

| Code | Meaning | What to do |
|---|---|---|
| `WRONG_USE` | The command or its options are not as expected | Use the form that `cause` shows |
| `UNKNOWN_COMMAND` | This command or tool does not exist | Look at [tools.md](tools.md) |
| `NAME_NOT_ALLOWED` | The owner has not allowed this name | The owner runs `sudo sigillum allow NAME` |
| `CERTIFICATE_UNKNOWN` | There is no certificate with this name | Look at `certificates` |
| `CERTIFICATE_LIMIT_REACHED` | There were three real certificates for exactly these names in a week. Let's Encrypt allows five, so Sigillum stops earlier | Wait until the time in `cause`. Sigillum then asks by itself |
| `CERTIFICATE_UNFIT` | Let's Encrypt sent a certificate that is damaged or does not fit the names or the key, so it was not used | Nothing, it is tried again. If it repeats, use `report` |
| `EXPIRES_SOON` | A certificate ends within two weeks and is not renewed yet | Look at `explain`, and repair the other faults first |
| `REQUEST_REFUSED` | Let's Encrypt refused something. Its reason is in `cause` | Read the reason. It is tried again by itself |
| `REVOKED_BEFORE` | Let's Encrypt says that a certificate was declared invalid before | Nothing. That is what was wanted |
| `ACCOUNT_GONE` | Let's Encrypt does not know the account any more | Nothing. Sigillum makes a new one |
| `SERVICE_SILENT` | Let's Encrypt, Cloudflare or its public DNS gave no answer, or is busy | Check the internet connection. It is tried again by itself |
| `ANSWER_DAMAGED` | A service sent an answer that cannot be right, so it was not used | Nothing, it is tried again. If it repeats, use `report` |
| `CLOCK_WRONG` | The clock of this server is wrong by more than an hour, so no date can be checked | The owner sets the clock, and checks it with `timedatectl` |
| `CURL_MISSING` | The program `curl` is missing, or older than 7.84 | The owner installs it |
| `DNS_KEY_MISSING` | The owner has not given a DNS key yet | The owner runs `sudo sigillum dns-key` |
| `DNS_KEY_REFUSED` | Cloudflare does not accept the DNS key, or the key gives no access to the domain | The owner makes a new key at Cloudflare and runs `sudo sigillum dns-key` |
| `DNS_REFUSED` | Cloudflare refused a change to the DNS. Its reason is in `cause` | Read the reason |
| `DNS_RECORD_NOT_VISIBLE` | The record that proves the domain did not appear at Cloudflare and in the public DNS within ten minutes | The owner checks that Cloudflare answers the DNS of this domain |
| `DNS_RECORD_LEFT` | A record of Sigillum could not be removed yet | Look at `doctor`. It is tried every minute |
| `DELIVERY_FAILED` | The files for a program cannot be written | The owner runs the command in `next` |
| `GROUP_NOT_SAFE` | An agent or a person is in the group that can read private keys | The owner does what `next` says. Never use the group of the agents for keys |
| `REPAIR_STOPPED` | The same files were damaged again and again, so they are not repaired any more | Find out what changes them, and then use `doctor --repair` |
| `DATA_UNREADABLE` | Something in the data folder is damaged, or cannot be read or changed | The owner checks the folder and the free space |
| `LOG_NOT_WRITTEN` | A log cannot be written | The owner checks the free space |
| `STORE_IN_USE` | Another Sigillum uses the data folder | The owner stops the other one |
| `CANNOT_LISTEN` | The socket cannot be made | The owner checks its folder |
| `SERVER_NOT_RUNNING` | Sigillum does not run | The owner runs the command in `next` |
| `NOT_ALLOWED` | This user may not use the socket | The owner adds the user to the group `sigillum` |
| `TOO_MANY_CALLS` | One user has too many programs that ask at the same time | Try again in a few seconds |
| `APPROVAL_NEEDED` | Only the owner can do this | Give the owner the exact command in `next`. An agent never runs it itself |
| `PREVIEW_OUTDATED` | The change would do something else than the preview that was confirmed | Read the new preview, and confirm that one |
| `CHANGES_PAUSED` | The emergency stop is on | The owner runs `sudo sigillum resume` |
| `CHANGE_LIMIT_REACHED` | There were too many changes in the last hour | Wait until the time in `until`, or the owner runs `sudo sigillum limit NUMBER` |
| `CHANGES_NOT_SAFE` | The log of changes cannot be read or written, so nothing is changed | The owner checks the data folder and the free space |
| `NOTHING_TO_UNDO` | There is no request and no stop to take back | Nothing |
| `REPORT_NOT_SAVED` | The report cannot be written into the current folder | Run it in a folder where you can write |
| `BACKUP_FAILED` | The backup could not be made or put back | Look at `cause`. After a failed `restore`, everything is as before |
| `INSTALL_FAILED` | Sigillum could not be installed, and what was begun was removed again. One that was there before stays | Look at `cause`, and at the log with the command in `next` |
| `NOT_INSTALLED` | Sigillum is not a service on this server | The owner installs it |
| `CHANGE_RUNNING` | Another command installs, changes or removes Sigillum at this moment | Wait until it has ended, and run the command again |
| `RELEASE_INVALID` | The file is not a release for this server, is older, or was changed | Download it again. Never install a file that this code refuses |
| `UPGRADE_FAILED` | The new version was not healthy, or could not be put in its place. `cause` says which version runs now | Use `report`, and stay on the version that works. When none runs, use `sudo sigillum rollback` |
| `NO_VERSION_BEFORE` | There is no earlier version to go back to | Nothing. An upgrade keeps the version before it |
| `UNINSTALL_FAILED` | A part could not be removed | Repair what `cause` says, and run the command again |
