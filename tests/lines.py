"""Which lines of the plugin no test ever runs. QGIS reads this file at its start: PYQGIS_STARTUP=tests/lines.py, T_LINES=folder.
Needs Python 3.12 or newer, where watching lines costs almost nothing: each line reports once and is then left alone.
python3 tests/lines.py FOLDER ZIP adds the folders of many runs up, and names the functions that never ran."""
import glob
import json
import os
import sys
import zipfile

seen = set()


def watch(folder):
    import atexit
    import threading
    import uuid
    mon, tool = sys.monitoring, 4
    mon.use_tool_id(tool, "lines")

    def line(code, n):
        if "interference_toolkit" in code.co_filename:
            seen.add((code.co_filename.replace("\\", "/").split("interference_toolkit/")[-1], n))
        return mon.DISABLE
    mon.register_callback(tool, mon.events.LINE, line)
    mon.set_events(tool, mon.events.LINE)
    path, done = os.path.join(folder, "lines-%s.json" % uuid.uuid4().hex[:8]), threading.Event()

    def keep():                           # again and again: a test may end QGIS without a goodbye
        while not done.wait(5):
            write()

    def write():
        with open(path + ".part", "w") as f:
            json.dump(sorted(seen.copy()), f)
        os.replace(path + ".part", path)
    threading.Thread(target=keep, daemon=True).start()
    atexit.register(done.set)


def lines_of(code):
    """Every line with code, and the functions with theirs."""
    own, inner = {n for _a, _b, n in code.co_lines() if n}, {}
    for c in code.co_consts:
        if hasattr(c, "co_lines"):
            lines, deeper = lines_of(c)
            inner[c.co_name + ":%d" % c.co_firstlineno] = lines - {c.co_firstlineno}
            inner.update({c.co_name + "." + k: v for k, v in deeper.items()})
            own |= lines
    return own, inner


def report(folder, plugin):
    ran = {tuple(x) for p in glob.glob(os.path.join(folder, "**", "lines-*.json"), recursive=True) for x in json.load(open(p))}
    if not ran:
        sys.exit("FAIL no run wrote its lines")
    rows, never, have, total = [], [], 0, 0
    with zipfile.ZipFile(plugin) as z:
        for name in sorted(n for n in z.namelist() if n.endswith(".py")):
            short = name.split("interference_toolkit/")[-1]
            every, functions = lines_of(compile(z.read(name), name, "exec"))
            got = {n for f, n in ran if f == short} & every
            have, total = have + len(got), total + len(every)
            rows.append((len(got) / max(1, len(every)), short, len(got), len(every)))
            never += ["%s %s (%d lines)" % (short, f, len(l)) for f, l in functions.items() if l and not l & got]
    print("| File | Lines that ran | |\n|---|---:|---:|")
    for share, short, a, b in sorted(rows):
        print("| %s | %d of %d | %d%% |" % (short, a, b, 100 * share))
    print("\n**%d%% of the lines ran in a test.** Functions that never ran: %d\n" % (100 * have / total, len(never)))
    print("\n".join("- " + x for x in never))
    if have < .85 * total:
        print("\nFAIL less than 85% of the lines are tested")
        sys.exit(1)


if os.environ.get("T_LINES") and "qgis.core" in sys.modules:
    if hasattr(sys, "monitoring"):
        watch(os.environ["T_LINES"])
elif __name__ == "__main__" and len(sys.argv) == 3:
    report(*sys.argv[1:])
