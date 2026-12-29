"""Review of step 1 by the second agent (B3, B8).

The tests were written from docs/design.md and the assignment, before proof/ was read.
Only the part "Adapter" was filled in afterwards, because it needs the program's interface.

    python3 review.py PROGRAM PEBBLE_FOLDER [COUNT]
"""
import base64, collections, json, os, re, subprocess, sys, tempfile

N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
Sample = collections.namedtuple("Sample", "key_pem csr_der message signature")


def openssl(*args, data=None):
    return subprocess.run(["openssl", *args], input=data, capture_output=True)


def temp(data):
    f = tempfile.NamedTemporaryFile(delete=False, dir=WORK)
    f.write(data)
    f.close()
    return f.name


def tlv(data, at=0):
    """One DER value: tag, content, end. Refuses what is BER but not DER."""
    tag, length, at = data[at], data[at + 1], at + 2
    if length & 0x80:
        size = length & 0x7F
        length = int.from_bytes(data[at:at + size], "big")
        assert size and data[at] and length >= 0x80, "length is not the shortest"
        at += size
    assert at + length <= len(data), "value runs past the end"
    body = data[at:at + length]
    if tag == 2:
        assert body and not (len(body) > 1 and body[0] == 0 and body[1] < 0x80), "number is not the shortest"
        assert body[0] < 0x80, "number is negative"
    if tag & 0x20:
        inner = 0
        while inner < len(body):
            inner = tlv(body, inner)[2]
    return tag, body, at + length


def public(key_pem):
    r = openssl("pkey", "-in", temp(key_pem), "-pubout", "-outform", "DER")
    assert r.returncode == 0, r.stderr
    return r.stdout


def scalar(key_pem):
    text = openssl("pkey", "-in", temp(key_pem), "-text", "-noout").stdout.decode()
    return int(re.sub(r"[\s:]", "", re.search(r"priv:([\s0-9a-f:]+)pub:", text)[1]), 16)


def der_signature(raw):
    def number(b):
        b = b.lstrip(b"\0") or b"\0"
        b = b"\0" + b if b[0] & 0x80 else b
        return bytes([2, len(b)]) + b
    body = number(raw[:32]) + number(raw[32:])
    return bytes([0x30, len(body)]) + body


def verifies(key_pem, message, raw):
    pub = temp(openssl("pkey", "-in", temp(key_pem), "-pubout").stdout)
    return openssl("dgst", "-sha256", "-verify", pub, "-signature", temp(der_signature(raw)),
                   temp(message)).returncode == 0


def csr(data, *args):
    return openssl("req", "-inform", "DER", "-in", temp(data), "-noout", *args)


# ---- Keys, requests and signatures

def test_01_keys_differ_and_are_in_range():
    keys = [scalar(s.key_pem) for s in SAMPLES]
    assert len(set(keys)) == len(keys), "the same key twice"
    assert all(0 < k < N for k in keys)


def test_02_key_bits_look_random():
    keys = [scalar(s.key_pem) for s in SAMPLES]
    for bit in range(256):
        ones = sum(k >> bit & 1 for k in keys)
        assert abs(ones - len(keys) / 2) < 3 * len(keys) ** 0.5, f"bit {bit}: {ones} of {len(keys)}"


def test_03_openssl_checks_every_key():
    for s in SAMPLES:
        r = openssl("pkey", "-in", temp(s.key_pem), "-check", "-noout")
        assert r.returncode == 0, r.stderr


def test_04_public_half_in_key_file_belongs_to_private_half():
    for s in SAMPLES:
        r = openssl("ec", "-in", temp(s.key_pem), "-check", "-noout")
        assert r.returncode == 0, r.stderr


def test_05_request_has_the_public_key_of_its_key():
    for s in SAMPLES:
        pem = csr(s.csr_der, "-pubkey").stdout
        assert openssl("pkey", "-pubin", "-outform", "DER", data=pem).stdout == public(s.key_pem)


def test_06_request_signature_is_good_and_a_changed_request_is_refused():
    for s in SAMPLES:
        r = csr(s.csr_der, "-verify")
        assert r.returncode == 0 and b"OK" in r.stdout + r.stderr, r.stderr
    bad = bytearray(SAMPLES[0].csr_der)
    bad[-1] ^= 1
    r = csr(bytes(bad), "-verify")
    assert b"verify OK" not in r.stdout + r.stderr


def test_07_request_asks_only_for_the_wanted_names():
    for i, s in enumerate(SAMPLES):
        text = csr(s.csr_der, "-text").stdout.decode()
        assert set(re.findall(r"DNS:([^\s,]+)", text)) == names(i), text


def test_08_request_is_strict_der_without_a_tail():
    for s in SAMPLES:
        assert tlv(s.csr_der)[2] == len(s.csr_der)


def test_09_message_signature_is_64_bytes_and_bound_to_key_and_message():
    for i, s in enumerate(SAMPLES):
        assert len(s.signature) == 64
        assert verifies(s.key_pem, s.message, s.signature)
        if i < 20:
            assert not verifies(s.key_pem, s.message + b"x", s.signature)
            assert not verifies(SAMPLES[i - 1].key_pem, s.message, s.signature)


def test_10_no_nonce_is_used_twice():
    rs = [s.signature[:32] for s in SAMPLES]
    assert len(set(rs)) == len(rs)


def test_11_short_numbers_occur_and_pass():
    """1 in 256 numbers starts with a zero byte. That is where hand-written DER breaks."""
    short = sum(s.signature[0] == 0 or s.signature[32] == 0 or scalar(s.key_pem) >> 248 == 0
                for s in SAMPLES)
    if len(SAMPLES) < 1000:
        return f"not judged: only {len(SAMPLES)} samples, {short} short"
    assert short, "none seen"
    return f"{short} short numbers in {len(SAMPLES)} samples"


# ---- run.py: does it notice a program that is wrong?

def mutant_is_refused(kind):
    code, out = run_harness(kind)
    assert code != 0, f"run.py accepted it: {out[-300:]}"
    return f"run.py: exit {code}, {out.strip().splitlines()[-1][:160] if out.strip() else 'no output'}"


def test_12_run_accepts_the_real_program():
    code, out = run_harness(None)
    assert code == 0, out[-800:]


def test_13_run_notices_another_key():
    return mutant_is_refused("key")


def test_14_run_notices_a_changed_request():
    return mutant_is_refused("request")


def test_15_run_notices_a_changed_signature():
    return mutant_is_refused("signature")


def test_16_run_notices_too_few_samples():
    return mutant_is_refused("fewer")


def test_17_run_notices_the_same_key_every_time():
    return mutant_is_refused("same")


def test_18_run_notices_a_wrong_certificate():
    return mutant_is_refused("certificate")


# ---- The certificate and curl

def test_19_curl_is_called_safely():
    """-q first, only https, no redirects, limits on time and size, no secret as an argument."""
    calls = curl_calls()
    assert calls, "curl was never called"
    faults = set()
    for args in calls:
        if args[0] not in ("-q", "--disable"): faults.add("-q is not first")
        if "--proto" not in args or args[args.index("--proto") + 1] != "=https": faults.add("not only https")
        if "--max-time" not in args and "-m" not in args: faults.add("no time limit")
        if "--max-filesize" not in args: faults.add("no size limit")
        if "-L" in args or "--location" in args: faults.add("follows redirects")
        if "-k" in args or "--insecure" in args: faults.add("does not check the server")
        if "PRIVATE KEY" in " ".join(args): faults.add("private key as an argument")
    assert not faults, sorted(faults)
    return f"{len(calls)} calls"


def test_20_an_untrusted_server_is_refused():
    code, out = run_with_wrong_root()
    assert code != 0, out
    return out.strip()[-200:]


# ---- Added after reading proof/

def test_21_run_notices_an_extra_name_in_a_request():
    return mutant_is_refused("extra")


def test_22_run_notices_a_private_key_that_does_not_fit_the_certificate():
    return mutant_is_refused("certkey")


def test_23_private_keys_are_not_readable_by_others():
    mode = os.stat(f"{WORK}/samples/0.key").st_mode & 0o777
    assert mode & 0o077 == 0, f"mode {mode:o}"


def test_24_the_call_to_the_test_dns_server_has_limits_too():
    calls = [c for c in all_curl_calls() if any("/set-txt" in a for a in c)]
    assert calls, "no call seen"
    assert all("--max-time" in c for c in calls), "no time limit"


# ---- Adapter: filled in after reading proof/
# Two changes to the tests above: the names differ for each sample, and the call to Pebble's DNS
# server, which only speaks HTTP, is judged by test 24 and not by test 19.

HERE = os.path.dirname(os.path.abspath(__file__))
WRAPPER = r"""#!/usr/bin/python3
import os, pathlib, shutil, subprocess, sys
kind, real, args = KIND, REAL, sys.argv[1:]
def ssl(*a): subprocess.run(["openssl", *map(str, a)], check=True, capture_output=True)
if kind == "fewer" and args[0] == "samples": args[2] = str(int(args[2]) - 1)
if kind == "root" and args[0] == "get":
    ssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-keyout", args[5] + "/x.key",
        "-out", args[5] + "/x.pem", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1")
    args[4] = args[5] + "/x.pem"
code = subprocess.run([real, *args]).returncode
if code: sys.exit(code)
f = pathlib.Path(args[1] if args[0] == "samples" else args[5])
def request(i, key, names):
    ssl("req", "-new", "-key", f / key, "-subj", "/", "-addext", "subjectAltName=" + names, "-out", f / f"{i}.csr")
if args[0] == "samples":
    n = int(args[2])
    if kind == "key": shutil.copy(f / "1.key", f / "0.key")
    if kind == "request":
        ssl("req", "-in", f / "0.csr", "-outform", "DER", "-out", f / "d")
        d = bytearray((f / "d").read_bytes()); d[-1] ^= 1; (f / "d").write_bytes(d)
        ssl("req", "-inform", "DER", "-in", f / "d", "-out", f / "0.csr")
    if kind == "signature":
        d = bytearray((f / "0.sig").read_bytes()); d[-1] ^= 1; (f / "0.sig").write_bytes(d)
    if kind == "same":
        for i in range(1, n):
            for e in ("key", "sig", "message"): shutil.copy(f / f"0.{e}", f / f"{i}.{e}")
            request(i, "0.key", f"DNS:*.home{i}.example,DNS:home{i}.example")
    if kind == "extra": request(0, "0.key", "DNS:*.home0.example,DNS:home0.example,DNS:evil.example")
else:
    if kind == "certificate":
        ssl("req", "-x509", "-key", f / "privkey.pem", "-subj", "/CN=x", "-addext", "subjectAltName=DNS:*.home.example", "-out", f / "fullchain.pem")
    if kind == "certkey":
        ssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", f / "privkey.pem")
"""


def names(i):
    return {f"*.home{i}.example", f"home{i}.example"}


def pem_bytes(text):
    return base64.b64decode("".join(l for l in text.splitlines() if not l.startswith("-")))


def raw(der):
    body = tlv(der)[1]
    _, r, at = tlv(body)
    _, s, end = tlv(body, at)
    assert end == len(body)
    return b"".join(int.from_bytes(x, "big").to_bytes(32, "big") for x in (r, s))


def samples(count):
    f = f"{WORK}/samples"
    os.mkdir(f)
    subprocess.run([PROGRAM, "samples", f, str(count)], check=True)
    read = lambda i, e: open(f"{f}/{i}.{e}", "rb").read()
    return [Sample(read(i, "key"), pem_bytes(read(i, "csr").decode()), read(i, "message"), raw(read(i, "sig")))
            for i in range(count)]


def run_harness(kind):
    program = PROGRAM
    if kind:
        program = f"{WORK}/mutant-{kind}"
        with open(program, "w") as f:
            f.write(WRAPPER.replace("KIND", repr(kind), 1).replace("REAL", repr(PROGRAM), 1))
        os.chmod(program, 0o755)
    r = subprocess.run([sys.executable, f"{HERE}/run.py", program, PEBBLE, "5"], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def run_with_wrong_root():
    return run_harness("root")


def all_curl_calls():
    """Replaces curl for one run, only in a throwaway container. Lines of --config become arguments."""
    assert os.geteuid() == 0 and (os.path.exists("/run/.containerenv") or os.path.exists("/.dockerenv")), \
        "not run: only in a container"
    log, real = f"{WORK}/curl.log", "/usr/bin/curl.real"
    os.rename("/usr/bin/curl", real)
    try:
        with open("/usr/bin/curl", "w") as f:
            f.write(f"""#!/usr/bin/python3
import json, subprocess, sys
a = sys.argv[1:]
data = sys.stdin.buffer.read() if "--config" in a else b""
open({log!r}, "a").write(json.dumps([a, data.decode()]) + "\\n")
sys.exit(subprocess.run([{real!r}, *a], input=data).returncode)
""")
        os.chmod("/usr/bin/curl", 0o755)
        code, out = run_harness(None)
        assert code == 0, out[-500:]
    finally:
        os.replace(real, "/usr/bin/curl")
    calls = []
    for line in open(log):
        args, config = json.loads(line)
        for l in config.splitlines():
            name, _, value = l.partition(" = ")
            args += ["--" + name] + ([value.strip('"')] if value else [])
        calls.append(args)
    os.remove(log)
    return calls


def curl_calls():
    # run.py itself calls curl with -sk. Those calls are not the program's.
    return [c for c in all_curl_calls() if c[0] != "-sk" and not any("/set-txt" in a for a in c)]


if __name__ == "__main__":
    PROGRAM, PEBBLE = map(os.path.abspath, sys.argv[1:3])
    COUNT = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    failed = 0
    with tempfile.TemporaryDirectory() as WORK:
        SAMPLES = samples(COUNT)
        for name, test in sorted(globals().copy().items()):
            if name.startswith("test_"):
                try:
                    print("pass", name, test() or "", flush=True)
                except Exception as e:
                    failed += 1
                    print("FAIL", name, type(e).__name__, str(e)[:500], flush=True)
    print(f"{failed} failed")
    sys.exit(failed != 0)
