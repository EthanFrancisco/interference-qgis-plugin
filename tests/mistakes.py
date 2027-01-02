"""Do the tests notice a mistake? (mutation testing)  python3 tests/mistakes.py PART OF [HOW MANY]   No QGIS needed.

Puts one small mistake at a time into a copy of the plugin's calculations: < becomes <=, + becomes -, a number changes by one, a
condition is turned round, a line is left out. The tests without QGIS then have to fail. A mistake that no test notices is listed:
either the code there does not matter, or a test is missing. PART of OF: many jobs share the mistakes."""
import ast
import concurrent.futures
import copy
import os
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["weeks.py", "history.py", "workbook.py", "rows.py", "tools/cells_interfered_wedge/core.py", "tools/source_finder/core.py", "tools/week_plan/planner.py", "site_names.py", "territory.py"]
TESTS = [["known_answers.py"], ["same_answer.py", "1", "6"], ["source_finder_check.py", "1", "0"], ["changed_files.py", "1", "60"]]
COMPARE = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
MATH = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult}


def places(tree):
    """(number of the node, kind, line) of everything that can be made wrong."""
    for n, node in enumerate(ast.walk(tree)):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Compare) and type(node.ops[0]) in COMPARE:
            yield n, "compare", line
        elif isinstance(node, ast.BinOp) and type(node.op) in MATH and not isinstance(node.left, (ast.Constant, ast.JoinedStr)) | isinstance(getattr(node.left, "value", 0), str):
            yield n, "math", line
        elif isinstance(node, ast.BoolOp):
            yield n, "and, or", line
        elif isinstance(node, (ast.If, ast.IfExp, ast.While)):
            yield n, "condition", line
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            yield n, "number", line
        elif isinstance(node, ast.Return) and node.value is not None and not isinstance(node.value, ast.Constant):
            yield n, "return nothing", line
        elif isinstance(node, (ast.Expr, ast.AugAssign)) and not isinstance(getattr(node, "value", None), ast.Constant):
            yield n, "left out", line


def spoil(tree, at, kind):
    tree = copy.deepcopy(tree)
    node = next(x for n, x in enumerate(ast.walk(tree)) if n == at)
    if kind == "compare":
        node.ops[0] = COMPARE[type(node.ops[0])]()
    elif kind == "math":
        node.op = MATH[type(node.op)]()
    elif kind == "and, or":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif kind == "condition":
        node.test = ast.UnaryOp(ast.Not(), node.test)
    elif kind == "number":
        node.value += 1
    elif kind == "return nothing":
        node.value = ast.Constant(None)
    else:
        for parent in ast.walk(tree):
            for field in ("body", "orelse", "finalbody"):
                rows = getattr(parent, field, None)
                if isinstance(rows, list) and node in rows:
                    rows[rows.index(node)] = ast.Pass()
    return ast.unparse(ast.fix_missing_locations(tree))


def noticed(name, text):
    """Runs the tests on a copy with this text, True when one of them fails."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(os.path.join(ROOT, "interference_toolkit"), tmp + "/interference_toolkit", ignore=shutil.ignore_patterns("roads", "icons", "guide", "__pycache__"))
        shutil.copytree(os.path.join(ROOT, "tests"), tmp + "/tests", ignore=shutil.ignore_patterns("__pycache__"))
        if text is not None:
            with open(os.path.join(tmp, "interference_toolkit", name), "w", encoding="utf-8") as f:
                f.write(text)
        for test in TESTS:
            try:
                if subprocess.run([sys.executable, os.path.join(tmp, "tests", test[0])] + test[1:], cwd=tmp, env=dict(os.environ, TMPDIR=tmp), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90).returncode:
                    return True
            except subprocess.TimeoutExpired:
                return True               # it never ends, which a person would notice too
    return False


if __name__ == "__main__":
    part, of, most = int(sys.argv[1]), int(sys.argv[2]), int((sys.argv + ["60"])[3])
    if noticed("", None):
        sys.exit("FAIL the tests already fail without a mistake")
    jobs = []
    for name in FILES:
        path = os.path.join(ROOT, "interference_toolkit", name)
        if os.path.exists(path):
            tree = ast.parse(open(path, encoding="utf-8").read())
            jobs += [(name, tree, *x) for x in places(tree)]
    random.Random(os.environ.get("T_SEED", "1")).shuffle(jobs)
    jobs = jobs[part % of::of][:most]
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        found = list(pool.map(lambda j: noticed(j[0], spoil(j[1], j[2], j[3])), jobs))
    for job, ok in sorted(zip(jobs, found), key=lambda x: (x[0][0], x[0][4])):
        if not ok:
            print("NOT NOTICED  %s:%d  %s" % (job[0], job[4], job[3]))
    print("MISTAKES %d noticed of %d" % (sum(found), len(jobs)))
