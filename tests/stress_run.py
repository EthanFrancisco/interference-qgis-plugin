"""Runs one job of stress_plan.py: JOB=(json) python3 tests/stress_run.py ZIP. The logs go to result/<id>/<seed>/, stress_sum.py reads them.

Settings of a job: T_OLDER = the release that is there before, T_SHARE = the files are in a shared folder of the network (Windows),
T_SCREEN = the size of the screen, T_LANG = the language of QGIS, T_THEME, T_QGIS = the package with QGIS for Windows."""
import concurrent.futures
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

sys.stdout.reconfigure(errors="backslashreplace")      # Windows prints in an old set of letters
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
job, ZIP = json.loads(os.environ["JOB"]), os.path.abspath(sys.argv[1])
env = dict(os.environ, **job["env"], T_ZIP=ZIP)
result = os.path.join(ROOT, "result", job["id"])
os.makedirs(result, exist_ok=True)
json.dump(job, open(os.path.join(result, "job.json"), "w"))
WIN, MAC, test, theme = os.name == "nt", sys.platform == "darwin", job["test"], env.get("T_THEME", "light")
older = env.get("T_OLDER", "")
if env.get("T_ANY"):           # a ZIP that says it works in any QGIS, for the versions before the oldest supported one
    ZIP = env["T_ZIP"] = os.path.join(ROOT, "older", "any.zip")
if "with-roads" in ZIP:
    env["T_ROADS"] = "1"
if older:
    env["T_OLDER"] = os.path.join(ROOT, "older", "interference_toolkit-%s.zip" % older)


def one(seed):
    began, mine = time.time(), dict(env, T_SEED=seed)
    out = os.path.join(result, seed)
    os.makedirs(out, exist_ok=True)
    if WIN:
        command = ["pwsh", "-File", os.path.join(ROOT, "tests", "run_windows.ps1")]
        command += ["-Speed"] if test == "speed" else [ZIP, theme] + ([] if older else ["-First"]) + ([] if test == "smoke" else ["-Test", test])
    elif test == "killed":
        command = ["bash", os.path.join(ROOT, "tests", "killed.sh")]
    elif test == "upgrade":              # the seed is a release
        command = ["bash", os.path.join(ROOT, "tests", "upgrade.sh"), seed]
    elif test == "faster":               # the seed is a release that is in the folder older/
        command = ["python3", os.path.join(ROOT, "tests", "faster.py"), os.path.join(ROOT, "older", "interference_toolkit-%s.zip" % seed)]
    else:
        mine.setdefault("T_MAX", "1500" if test in ("many_weeks", "fails_at") else "900")
        command = ["bash", os.path.join(ROOT, "tests", "run.sh"), theme] + ([] if test == "smoke" else [test])
    tmp = os.path.join(ROOT, "tmp", job["id"] + "-" + seed)
    if not WIN:
        os.makedirs(tmp, exist_ok=True)
        mine["TMPDIR"] = tmp
    if env.get("T_COVER"):
        mine.update(PYQGIS_STARTUP=os.path.join(ROOT, "tests", "lines.py"), T_LINES=out)
    if test == "speed" and older:          # the same actions with an earlier release
        mine["T_PKG"] = os.path.join(ROOT, "older", older)
        zipfile.ZipFile(env["T_OLDER"]).extractall(mine["T_PKG"])
    with open(os.path.join(out, "run.txt"), "w", encoding="utf-8", errors="replace") as f:
        code = subprocess.run(command, env=mine, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode
    # what tells why a run stopped
    for path in [] if WIN else glob.glob(tmp + "/tmp.*/steps.txt") + glob.glob(tmp + "/tmp.*/crash.txt") + glob.glob(tmp + "/tmp.*/qgis.txt") + (glob.glob(tmp + "/tmp.*/*.png") if MAC else []):
        shutil.copy(path, out)
    with open(os.path.join(out, "end.txt"), "w") as f:
        f.write("%d %d" % (code, time.time() - began))
    shutil.rmtree(tmp, ignore_errors=True)
    print("%s seed %s: %s in %d s" % (job["name"], seed, "ok" if code == 0 else "FAILED (%d)" % code, time.time() - began), flush=True)
    if env.get("T_DEBUG") and WIN:
        print("\n".join(x[:200] for x in open(os.path.join(out, "run.txt"), encoding="utf-8", errors="replace").read().splitlines() if x.startswith("debugger:")), flush=True)
    if code:             # the uploaded files can't be opened everywhere, the log can
        for name in ("run.txt", "steps.txt", "crash.txt", "qgis.txt"):
            path = os.path.join(out, name)
            if os.path.exists(path):
                lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
                at = [n for n, x in enumerate(lines) if x.strip() == "CRASHED"]
                if at:
                    print("\n".join(x[:200] for x in lines[at[-1]:at[-1] + 400]))
                print("\n".join(["--- %s, the end" % name] + [x[:300] for x in [x for n, x in enumerate(lines) if any(y.startswith(("FAIL uncaught", "FAIL exception")) for y in lines[max(0, n - 14):n + 1]) or x.startswith("FAIL")][:60] + lines[-15:]]), flush=True)
    if test in ("speed", "faster"):
        print(open(os.path.join(out, "run.txt"), encoding="utf-8", errors="replace").read(), flush=True)
    return code


with concurrent.futures.ThreadPoolExecutor(1 if WIN or MAC else job["at"]) as pool:
    codes = list(pool.map(one, job["seeds"].split()))
sys.exit(any(codes))
