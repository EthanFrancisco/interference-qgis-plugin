"""Is this version slower or hungrier than an earlier one?  python3 tests/faster.py OLDER.zip [RUNS]   Needs qgis and xvfb-run.

Runs speed.sh with the older and with this version in turns on the same computer, and takes the best time of each action: what
another program takes away only ever makes a time longer. FAIL when an action takes 1.5 times as long and a fifth of a second more, when QGIS stands
still that much longer, or when a run takes a quarter more memory."""
import os
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
older, tmp = tempfile.mkdtemp(), tempfile.mkdtemp()
zipfile.ZipFile(sys.argv[1]).extractall(older)
best = {"older": {}, "this": {}}
bad = []
for run in range(int((sys.argv + ["2"])[2])):
    for which, folder in (("older", older), ("this", ROOT)):
        text = subprocess.run(["bash", os.path.join(ROOT, "tests", "speed.sh"), folder], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, T_DATA=tmp + "/data")).stdout.decode("utf-8", "replace")
        if not re.search("^END", text, re.M) or re.search("^FAIL", text, re.M) and which == "this":
            print(text[-3000:])
            bad.append("the %s version did not finish" % which)
        rows = [(m.group(1).strip(), float(m.group(2)), float(m.group(3))) for m in re.finditer(r"^(.+?) +(\d+) ms   frozen +(\d+) ms", text, re.M)]
        rows += [("memory, highest (MB)", max(map(float, re.findall(r"highest (\d+) MB", text)), default=0), 0)]
        for name, took, frozen in rows:
            was = best[which].get(name, (1e9, 1e9))
            best[which][name] = min(was[0], took), min(was[1], frozen)
print("%-48s %9s %9s %9s %9s" % ("best of the runs, in ms", "older", "this", "frozen", "this"))
for name, (took, frozen) in best["this"].items():
    was = best["older"].get(name)
    print("%-48s %9s %9.0f %9s %9.0f" % (name, "%.0f" % was[0] if was else "-", took, "%.0f" % was[1] if was else "-", frozen))
    if was:
        worse = (lambda a, b: b > 1.25 * a) if name.startswith("memory") else (lambda a, b: b > 1.5 * a and b > a + 200)
        if worse(was[0], took) or worse(was[1], frozen):
            bad.append("slower than before: %s, %.0f and not %.0f, frozen %.0f and not %.0f" % (name, took, was[0], frozen, was[1]))
for x in bad:
    print("FAIL", x)
print("PASS nothing is slower" if not bad else "", "\nEND")
sys.exit(bool(bad))
