"""Nothing private may be in the repository or in the ZIP, as everyone can read both: python3 tests/private.py [ZIP...]

It looks for kinds of things, as the list of words itself would tell them: addresses, keys, files with data, places on someone's
computer, precise numbers of rows. Words that only the team knows can be put in the secret PRIVATE_WORDS of the repository,
separated by commas; they are never printed."""
import io
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORDS = [w.strip().lower() for w in os.environ.get("PRIVATE_WORDS", "").split(",") if len(w.strip()) > 2]
DATA = (".sqlite", ".gpkg", ".csv", ".tsv", ".xls", ".xlsx", ".xlsm", ".xlsb", ".model3", ".qgz", ".qgs", ".shp", ".dbf", ".kml", ".kmz", ".geojson", ".pem", ".key", ".env", ".ips", ".dmp", ".log")
KINDS = {
    "an e-mail address": r"\b[\w.+-]+@(?!users\.noreply|anthropic\.com|example\.|github\.com|2x\b|3x\b)[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|ph|io|co|edu|gov)\b",
    "a phone number": r"(?<![\d.])(?:\+63|0)9\d{2}[ -]?\d{3}[ -]?\d{4}(?![\d.])",
    "a key": r"\b(?:gh[opsu]_\w{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|AIza[\w-]{35}|sk-[\w-]{30,}|xox[bap]-[\w-]{20,})|-----BEGIN [A-Z ]*PRIVATE KEY",
    "an address of a document": r"https?://(?:docs|drive|sheets|forms)\.google\.com/\S*[\w-]{20,}|https?://(?:www\.)?appsheet\.com/\S+|https?://[\w-]+\.sharepoint\.com\S*",
    "a folder of a person": r"[A-Z]:\\+Users\\+(?!runner|me\b|you\b|name\b|Public)\w+|/Users/(?!runner|me\b|you\b|name\b)\w+/|/home/(?!user\b|runner\b|me\b)\w+/",
    "a precise number of rows": r"(?<![\d.,])(?:2[0-4]\d|3[5-9]\d)[,.]?(?!\d00)\d{3}(?![\d.,]|\w) (?:rows|cells|lines|sites)\b",
    "an address in a network": r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?![\d.])",
}
found = []


def look(place, name, data):
    low = name.lower()
    if low.endswith(DATA):
        found.append((place, name, 0, "a file with data"))
    if low.endswith((".zip",)) and data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for x in z.namelist():
                look(place + " > " + os.path.basename(name), x, z.read(x))
        return
    # of a picture only the words that programs put beside it
    text = " ".join(x.decode("latin-1") for x in re.findall(rb"(?:tEXt|iTXt|eXIf)([^\x00-\x08]{4,200})", data)) if low.endswith((".png", ".gif", ".jpg", ".webp")) else data.decode("utf-8", "replace") if b"\0" not in data[:2000] else ""
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rule in KINDS.items():
            if re.search(rule, line):
                found.append((place, name, n, kind))
        plain = line.lower()
        if any(re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(w), plain) for w in WORDS):
            found.append((place, name, n, "a word of the team"))


files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
for name in files:
    if name and os.path.exists(os.path.join(ROOT, name)):
        with open(os.path.join(ROOT, name), "rb") as f:
            look("repository", name, f.read())
for path in sys.argv[1:]:
    with open(path, "rb") as f:
        look("ZIP", path, f.read())
for place, name, line, kind in sorted(set(found)):       # what it is isn't printed, as everyone can read this
    print("FAIL %s, %s, line %d: looks like %s" % (place, name, line, kind))
print("%s %d files, %d words of the team known, %d problems" % ("FAIL" if found else "PASS", len(files) + len(sys.argv) - 1, len(WORDS), len(set(found))))
sys.exit(bool(found))
