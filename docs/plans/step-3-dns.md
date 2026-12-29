# Step 3: DNS at Cloudflare

**Goal:** only records that Sigillum made are ever removed, also after a crash at every step.

## Facts that were checked

- Cloudflare's API finds a domain with `GET /zones?name=`, and a record with `GET /zones/ID/dns_records?type=TXT&name=`. It shows the text of a record with or without quotes.
- It refuses a second record with the same name and text (code 81058).
- The name of a record for `*.home.example` and for `home.example` is the same, so one order can need two records with one name.

## Decisions

- **A list on disk** has each record before Cloudflare is asked to make it: its domain, name and text. After a crash, every record on the list is looked up and removed.
- **What may be removed:** only a record whose name and text are both on the list, and whose name starts with `_acme-challenge.`. The text is a checksum over Sigillum's own key, so nobody else can have made the same one before. The id always comes from looking the record up again.
- A record with that name and text that is already there and is not on the list is used, and not removed.
- When Cloudflare does not show a record on the list, it stays there for ten minutes, because Cloudflare may still make it or be wrong.
- **Visible** means that the public DNS service shows it over HTTPS. Sigillum waits at most ten minutes, with longer pauses each time.
- The domain is looked up from the names that the owner allowed. Nothing in an answer chooses a name.

## Tasks, each with failing tests first

1. The pretend Cloudflare in `tests/world.py`, with records of the owner that must stay.
2. Finding the domain, making, waiting and removing.
3. The list on disk, and stopping by force before and after every request.
4. Broken and hostile answers of Cloudflare and of the public DNS.

## End check

`python3 tests/dns.py` on x86-64 and arm64.
