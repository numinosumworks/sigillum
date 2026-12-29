#!/bin/sh
# Runs every quick check and stops at the first failure.
set -eu
cd "$(dirname "$0")/.."

# Downloads the packages when this computer does not have them yet. That must not change package.lock.
blood pkg fetch
git diff --exit-code package.lock
blood check
blood lint
blood test
blood build sigillum.main --opt z -o target/sigillum
target/sigillum version
tools/check-errors.sh
python3 tools/make-docs.py target/sigillum --check
echo "ok: every quick check passed"
