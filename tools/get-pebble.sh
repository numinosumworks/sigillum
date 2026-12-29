#!/bin/sh
# Downloads Pebble and its test DNS server for this processor, and checks their hashes.
# Use: tools/get-pebble.sh FOLDER
set -eu
folder=$1
case "$(uname -m)" in
    x86_64) arch=amd64
        pebble=7e33cf3e426b67e9e647c44e8cc91683caa8ab331f7a99e5e27fcee291c4c7e2
        dns=00b2c5ef525cd8ad56cda898a7cac6169a10b0fd3f2a7456fe0cec92e7b36cb6 ;;
    aarch64) arch=arm64
        pebble=1dc8fa9b1dd68529eb62fe685d3a40d5929cea8a17fefbff0940aed0901a1a47
        dns=3e8af6b09afbe06f8274caeeabccf4972fd433226d6592e6cc7bf90006cc1982 ;;
    *) echo "no Pebble for this processor" >&2; exit 1 ;;
esac
mkdir -p "$folder"
get() {
    curl -fsSL --proto '=https' --retry 3 -o "$folder/$1.tar.gz" "https://github.com/letsencrypt/pebble/releases/download/v2.10.3/$1-linux-$arch.tar.gz"
    echo "$2  $folder/$1.tar.gz" | sha256sum -c -
    tar -xzf "$folder/$1.tar.gz" -C "$folder" --strip-components 3
    rm "$folder/$1.tar.gz"
    # The archive does not mark it as a program.
    chmod +x "$folder/$1"
}
get pebble "$pebble"
get pebble-challtestsrv "$dns"
