"""Sums up the logs of a stress round in a few lines: python3 tests/stress_sum.py FOLDER. The same problem in many runs is one line."""
import collections
import glob
import json
import os
import re
import sys

same = lambda text: re.sub(r"\d+", "#", re.sub(r"0x[0-9a-f]+|'[^']*[\\/][^']*'|\S*[\\/]\S*", "..", text))[:110]
problems, rows, files = collections.OrderedDict(), [], sorted(glob.glob(os.path.join(sys.argv[1], "**", "job.json"), recursive=True))
for path in files:
    job, runs, passed, bad, took = json.load(open(path)), 0, 0, 0, 0
    here = "%s, %s" % (job["on"], job["name"])
    for run in sorted(glob.glob(os.path.join(os.path.dirname(path), "*", "run.txt"))):
        folder, text = os.path.dirname(run), open(run, encoding="utf-8", errors="replace").read()
        runs += 1
        passed += len(re.findall(r"^PASS", text, re.M))
        end = os.path.join(folder, "end.txt")
        code, seconds = open(end).read().split() if os.path.exists(end) else ("?", "0")
        took += int(seconds)
        found = [(same(m.group(1)), m.group(0)) for m in re.finditer(r"^FAIL (.*(?:\n(?!PASS|FAIL|END|LOG|steps|slow).*){0,14})", text, re.M)]
        if code != "0" and not found:
            tail = ""
            for name in ("steps.txt", "crash.txt", "qgis.txt"):
                if os.path.exists(os.path.join(folder, name)):
                    part = open(os.path.join(folder, name), encoding="utf-8", errors="replace").read().strip().splitlines()
                    if name == "crash.txt":      # the first lines have the thread that crashed
                        at = max([i for i, l in enumerate(part) if "atal" in l] or [0])
                        part = part[at:at + 25]
                    tail += "\n-- %s\n%s" % (name, "\n".join(x[:200] for x in part[-25:]))
            lines = text.strip().splitlines()
            found = [("stopped without an end", "stopped without an end (code %s, %s s)\n%s%s" % (code, seconds, "\n".join(x[:200] for x in (lines[-70:] if not tail else lines[-4:])), tail))]
        bad += bool(found)
        for key, full in dict(found).items():
            problems.setdefault(key, []).append((here, os.path.basename(folder), full))
    rows.append("%-34s %3d runs, %6d checks, %2d with problems, %4d min" % (here[:34], runs, passed, bad, took // 60))
print("\n".join(rows))
print("\n%d kinds of problems\n" % len(problems))
for key, seen in sorted(problems.items(), key=lambda x: -len(x[1])):
    print("=" * 3, "%d x" % len(seen), "; ".join(sorted({"%s (%s)" % (a, b) for a, b, _ in seen})[:8]))
    print(seen[0][2][:int(os.environ.get("SUM_LONG") or 1500)], "\n")
