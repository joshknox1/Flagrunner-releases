#!/usr/bin/env python3
"""Puts the complete game together from the pieces of the newest release, for people who do not have it yet.
Takes the folder with the release's .note files, and writes the archives into the folder "made"."""
import base64, hashlib, io, os, re, struct, subprocess, sys, tarfile, tempfile, urllib.request, zipfile, zlib

KEY = "abb153680091732c925df2096f45cb26b13b0e070dc762dfaaba9fd9cf8a6e28"      # what the game itself trusts too


def fetch(url):
    if not url.startswith("https://github.com/joshknox1/Flagrunner-releases/releases/download/"):
        sys.exit("An address that is not ours: " + url)
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def signed(data):
    sig, _, body = data.partition(b"\n")
    with tempfile.TemporaryDirectory() as d:
        for name, what in (("key", bytes.fromhex("302a300506032b6570032100" + KEY)), ("sig", base64.b64decode(sig)), ("body", body)):
            with open(os.path.join(d, name), "wb") as f:
                f.write(what)
        subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER", "-inkey", d + "/key", "-sigfile", d + "/sig", "-in", d + "/body"], check=True)
    return body.decode()


def make(note):
    says = dict(line.split("=", 1) for line in note.splitlines() if not line.startswith("note="))
    index = fetch(says["at"] + "/" + says["index"])
    if hashlib.sha256(index).hexdigest() != says["index_sum"]:
        sys.exit("The index is damaged")
    b = io.BytesIO(index)
    if b.readline() != b"FLAGRUNNER PIECES 2\n":
        sys.exit("An index of another kind")
    def n(form):
        return struct.unpack("<" + form, b.read(struct.calcsize("<" + form)))
    held, many, whole = n("III")
    packs = []
    for _ in range(held):
        path = b.read(n("H")[0]).decode()
        packs.append((path, n("I")[0]))
    pieces = [n("16sIIII") for _ in range(many)]
    data = {}
    for i in sorted({p[3] for p in pieces}):
        data[i] = fetch(says["at"] + "/" + packs[i][0])
        if len(data[i]) != packs[i][1]:
            sys.exit(packs[i][0] + " is not whole")
    version = re.sub(r"[^0-9A-Za-z.]", "", says["version"])
    os.makedirs("made", exist_ok=True)
    linux = says["platform"] == "linux"
    name = f"made/Flagrunner-{version}-{'linux.tar.gz' if linux else 'windows.zip'}"
    out = tarfile.open(name, "w:gz", compresslevel=6) if linux else zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED)
    for _ in range(whole):
        path = b.read(n("H")[0]).decode()
        runs, size, total, count = n("BQ32sI")
        parts = []
        for i in n(f"{count}I"):
            mark, raw, packed, pack, at = pieces[i]
            piece = data[pack][at:at + packed]
            parts.append(zlib.decompress(piece) if packed != raw else piece)
        body = b"".join(parts)
        if len(body) != size or hashlib.sha256(body).digest() != total:
            sys.exit(path + " did not come out right")
        if linux:
            entry = tarfile.TarInfo("Flagrunner/" + path)
            entry.size, entry.mode = size, 0o755 if runs else 0o644
            out.addfile(entry, io.BytesIO(body))
        else:
            out.writestr("Flagrunner/" + path, body)
    out.close()
    print(name, os.path.getsize(name))


folder = sys.argv[1]
for f in sorted(os.listdir(folder)):
    if f.endswith(".note"):
        with open(os.path.join(folder, f), "rb") as g:
            make(signed(g.read()))
