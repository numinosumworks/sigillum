# The first certificate from Let's Encrypt

All tests of Sigillum use [Pebble](https://github.com/letsencrypt/pebble) and a pretend Cloudflare. This is the one part that only the owner can do: a certificate for a real domain, from Let's Encrypt's own test server.

You need a server with Debian 12 or 13 or Ubuntu 24.04 or 26.04, and a domain whose DNS is at Cloudflare. Take a domain that is not used for anything important. Replace `home.example` with it everywhere.

## 1. Make the DNS key

1. Open [API tokens](https://dash.cloudflare.com/profile/api-tokens) at Cloudflare and choose **Create Token**, then **Edit zone DNS**.
2. Under **Zone Resources**, choose **Include**, **Specific zone** and this one domain.
3. Create it, and keep the page open. Never paste the key into a file, a chat or a command.

## 2. Install

There is no release yet, so build the program on the server, with [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) and Clang 16 or newer:

```sh
git clone --branch feat/first-version https://github.com/numinosumworks/sigillum.git
cd sigillum
blood pkg fetch
blood build sigillum.main --opt z -o target/sigillum
sudo target/sigillum install
```

A program that you build yourself accepts no release, so `sudo sigillum upgrade` refuses every file. To change to a newer version, run `sudo sigillum uninstall`, which keeps all certificates and keys, then build and install again. When certificates go to a folder, the installation finds that again by itself.

## 3. Get a test certificate

Each command that shows a preview prints the command that confirms it. Run that one too.

```sh
sudo sigillum allow '*.home.example'
sudo sigillum dns-key
sudo sigillum request '*.home.example'
sudo sigillum certificates
```

`dns-key` asks for the key without showing it, and tries it with a record that it removes again. The certificate comes after one to ten minutes. When it does not, `sudo sigillum explain` says why.

**It worked when** `certificates` shows `valid, only a test`. No device trusts such a certificate, and that is right here. Then look at the DNS page of Cloudflare: no record with the name `_acme-challenge` may be left.

## 4. Real certificates, when you want them

Do this only after step 3 worked. Let's Encrypt limits real certificates per week, and lists every name publicly.

```sh
sudo sigillum live on
```

To hand certificates to Nekyia:

```sh
sudo sigillum deliver /etc/nekyia/certificates --group nekyia-keys
```

## Undo everything

```sh
sudo sigillum uninstall --with-data
```

Then delete the DNS key on the same page of Cloudflare.

## Write down the result

Tick the open point in the table of [progress.md](plans/progress.md), with the date and the server. Never write the key there.
