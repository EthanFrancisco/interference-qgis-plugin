"""Sums up the logs of a stress round in a few lines: python3 tests/stress_sum.py FOLDER. The same problem in many runs is one line.
With TABLE=file, which QGIS versions the plugin works in goes there as a table. Ends with 1 when there is a problem that counts."""
import collections
import glob
import json
import os
import re
import sys

same = lambda text: re.sub(r"\d+", "#", re.sub(r"0x[0-9a-f]+|'[^']*[\\/][^']*'|\S*[\\/]\S*", "..", text))[:110]
hard, tested = set(), {}
problems, rows, files = collections.OrderedDict(), [], sorted(glob.glob(os.path.join(sys.argv[1], "**", "job.json"), recursive=True))
for path in files:
    job, runs, passed, bad, took = json.load(open(path)), 0, 0, 0, 0
    here = job.get("label") or "%s, %s" % (job["on"], job["name"])
    if job.get("system") == "Windows" and job["on"] != "win":
        here = "%s %s" % (job["on"], here)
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
            hard.update([] if job.get("soft") else [key])
    if job["id"].startswith("versions"):
        tested.setdefault(tuple(int(x) for x in re.findall(r"\d+", job["on"])) or (99,), {}).setdefault(job["system"], []).append((passed, bad, job.get("soft")))
    rows.append("%-34s %3d runs, %6d checks, %2d with problems, %4d min" % (here[:34], runs, passed, bad, took // 60))
print("\n".join(rows))
print("\n%d kinds of problems\n" % len(problems))
for key, seen in sorted(problems.items(), key=lambda x: -len(x[1])):
    print("=" * 3, "%d x" % len(seen), "; ".join(sorted({"%s (%s)" % (a, b) for a, b, _ in seen})[:8]))
    print(seen[0][2][:int(os.environ.get("SUM_LONG") or 1500)], "\n")

if os.environ.get("TABLE") and tested:
    systems = sorted({s for row in tested.values() for s in row}, key=lambda s: (s not in ("Linux", "Windows"), s))
    with open(os.environ["TABLE"], "w", encoding="utf-8") as f:
        f.write("| QGIS | %s |\n|---%s|\n" % (" | ".join(systems), "|---" * len(systems)))
        for v, row in sorted(tested.items()):
            cells = []
            for s in systems:
                runs = row.get(s, [])
                passed, bad = sum(x[0] for x in runs), sum(x[1] for x in runs)
                cells.append("" if not runs else "works, %d checks" % passed if not bad else ("%d problems, %d checks passed" % (bad, passed)))
            f.write("| %s | %s |\n" % ("nightly" if v == (99,) else ".".join(map(str, v)), " | ".join(cells)))
if os.environ.get("KEYS"):
    json.dump(sorted(hard), open(os.environ["KEYS"], "w"))
sys.exit(bool(hard))
