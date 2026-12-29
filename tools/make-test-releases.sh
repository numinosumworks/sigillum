#!/bin/sh
# Makes the releases for tests/install.py, signed with a throwaway key: two that work, and six
# that are broken on purpose.
#
# Use: tools/make-test-releases.sh FOLDER
set -eu
cd "$(dirname "$0")/.."
folder=$(realpath "$1")
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
openssl genpkey -algorithm ed25519 -out "$work/key"
public=$(openssl pkey -in "$work/key" -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
line=$(openssl pkey -in "$work/key" -pubout | sed -n 2p)

# make NAME VERSION [FILE EXPRESSION]: a release of a copy of the source, changed with sed.
make() {
    copy="$work/$1"
    mkdir -p "$copy/tools" "$folder/$1"
    cp -r src install.sh package.blood package.lock "$copy/"
    cp tools/make-release.sh "$copy/tools/"
    sed -i "s|^const RELEASE_KEY: str = .*|const RELEASE_KEY: str = \"$public\"|" "$copy/src/release.blood"
    sed -i "s|^PUBLIC_KEY=.*|PUBLIC_KEY='$line'|" "$copy/install.sh"
    sed -i "s|^const VERSION: str = .*|const VERSION: str = \"$2\"|" "$copy/src/main.blood"
    if [ $# -gt 2 ]; then
        cp "$copy/src/$3" "$work/before"
        sed -i "$4" "$copy/src/$3"
        if cmp -s "$copy/src/$3" "$work/before"; then echo "the change for $1 does not fit any more" >&2; exit 1; fi
    fi
    (cd "$copy" && blood pkg fetch > /dev/null && tools/make-release.sh "$work/key" "$folder/$1")
    mv "$folder/$1"/*.release "$folder/$1.release"
    rmdir "$folder/$1"
    cp "$copy/install.sh" "$folder/install.sh"
}

make first 0.1.0
make second 0.2.0
# Destroys what it finds, turns the emergency stop on, and ends.
make ends 0.3.0 main.blood 's|^priv fn run_serve(.*{$|&\n    std.sys.Fs.write("/var/lib/sigillum/paused.json", []) ?? ()\n    std.sys.Fs.remove("/var/lib/sigillum/settings.json") ?? ()\n    if args.is_empty() { return (1, "") }|'
# Runs, and never answers.
make silent 0.3.0 main.blood 's|^priv fn run_serve(.*{$|&\n    std.sys.Clock.sleep(std.time.millis(3600000))|'
# Answers, but looks for its data in another place.
make forgets 0.3.0 serve.blood 's|data: str = "/var/lib/sigillum"|data: str = "/var/lib/sigillum/new"|'
# Answers well, and ends after four seconds.
make brief 0.3.0 serve.blood 's|Signals.wait(signals, .None)|Signals.wait(signals, .Some(4_000_000_000))|'

# forge NAME EXPRESSION: the first release with other signed lines, changed with sed.
forge() {
    head -n 5 "$folder/first.release" | sed "$2" > "$work/text"
    if head -n 5 "$folder/first.release" | cmp -s - "$work/text"; then echo "the change for $1 does not fit any more" >&2; exit 1; fi
    openssl pkeyutl -sign -inkey "$work/key" -rawin -in "$work/text" -out "$work/signature"
    { cat "$work/text"; echo "signature $(openssl base64 -A -in "$work/signature")"; tail -n +7 "$folder/first.release"; } > "$folder/$1.release"
}

# Signed well, for a processor that this is not.
forge foreign 's/^processor x86_64$/processor other/; s/^processor arm64$/processor x86_64/; s/^processor other$/processor arm64/; s/^version .*/version 0.9.0/'
# Signed well, with a program that says another version.
forge liar 's/^version .*/version 0.9.0/'
