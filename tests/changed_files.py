"""Files with damage that nobody thought of (fuzzing). No QGIS needed: python3 tests/changed_files.py FIRST RUNS

Takes good files and changes something at random: bytes, cells, lines, headers, and the parts inside an Excel workbook. Reading them
may fail, but only with a message for people (ValueError or OSError), never with another error, and never for long."""
import importlib.util
import os
import random
import sys
import time
import traceback
import warnings
import zipfile

spec = importlib.util.spec_from_file_location("same_answer", os.path.join(os.path.dirname(os.path.abspath(__file__)), "same_answer.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
warnings.filterwarnings("ignore")             # zipfile, about names that are there twice
CELLS = ["", " ", "nan", "inf", "-inf", "1e999", "-0", "0", "9" * 400, "1,5", "1.5.5", "'", '"', '""', "=1+1", "#N/A", "\u00a0", "\u202e\u0627", "\U0001f600", "\0", "\r",
         "12/32/2026", "2026-13-01", "T9.X", ".....", "-L1", "NET 001-1", "true", "x" * 40000]
LIMIT = 20                                    # seconds for one file


def bytes_of(R, data):
    data = bytearray(data)
    for _ in range(R.choice([1, 1, 3, 20])):
        at, size = R.randrange(len(data) or 1), R.choice([1, 2, 16, 300])
        what = R.randrange(6)
        if what == 0:
            data[at:at + 1] = bytes([R.randrange(256)])
        elif what == 1:
            del data[at:at + size]
        elif what == 2:
            data[at:at] = data[at:at + size]
        elif what == 3:
            data[at:at] = R.choice([b'"', b"\0", b"\r", b"\n\n", b",,,,", b"\xff\xfe", b"<", b"&", b"\xc3"])
        elif what == 4 and R.random() < .3:
            del data[at:]
        else:
            b = R.randrange(len(data) or 1)
            data[at:at + size], data[b:b + size] = data[b:b + size], data[at:at + size]
    return bytes(data)


def rows_of(R, rows, heads):
    rows, heads = [dict(r) for r in rows], list(heads)
    for _ in range(R.choice([1, 2, 10])):
        what = R.randrange(7)
        if what < 3 and rows:
            R.choice(rows)[R.choice(heads)] = R.choice(CELLS)
        elif what == 3:
            heads[R.randrange(len(heads))] = R.choice(CELLS[:-1] + heads)
        elif what == 4:
            heads.pop(R.randrange(len(heads)))
        elif what == 5:
            heads.insert(R.randrange(len(heads)), R.choice(heads))
        elif rows:
            h = R.choice(heads)
            for r in rows:
                r[h] = R.choice(CELLS[:-1])
    return rows, heads


def workbook_of(R, path):
    """Changes one of the parts inside the workbook."""
    with zipfile.ZipFile(path) as z:
        parts = [(n, z.read(n)) for n in z.namelist()]
    at = R.randrange(len(parts))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, (name, data) in enumerate(parts):
            if n == at:
                if R.random() < .1:
                    continue
                data = bytes_of(R, data)
            z.writestr(name, data)


def main(first, runs):
    good = told = 0
    wrong = {}
    for seed in range(first, first + runs):
        R = random.Random(seed)
        weekly, master = S.network(random.Random(seed % 50))
        kind = R.choice(["cells", "bytes", "inside", "zip"]) if S.openpyxl else R.choice(["cells", "bytes"])
        which, excel = R.randrange(2), kind in ("inside", "zip") or kind == "cells" and S.openpyxl and R.random() < .2
        tables, paths = [(weekly, S.W_HEADS), (master, S.M_HEADS)], []
        for n, (rows, heads) in enumerate(tables):
            if n == which and kind == "cells":
                rows, heads = rows_of(R, rows, heads)
            try:
                paths.append((S.to_excel if excel and n == which else S.to_csv)("f%d" % n, rows, heads))
            except ValueError:                # openpyxl does not write such a cell
                paths.append(S.to_csv("f%d" % n, rows, heads))
            except S.openpyxl.utils.exceptions.IllegalCharacterError:
                paths.append(S.to_csv("f%d" % n, rows, heads))
        path = paths[which]
        if kind == "inside":
            workbook_of(R, path)
        elif kind != "cells":
            data = open(path, "rb").read()
            open(path, "wb").write(bytes_of(R, data))
        t = time.time()
        try:
            facts, cells = S.answer(*paths)
            h = S.H.History(os.path.join(S.OUT, "f%d.sqlite" % seed))
            h.save(facts["week"] or "2026WK52", cells)
            h.timeline()
            os.remove(h.path) if os.path.exists(h.path) else None
            good += 1
        except (ValueError, OSError) as e:
            told += 1
            if not str(e).strip() or type(e) not in (ValueError, OSError) and not isinstance(e, OSError):
                wrong.setdefault("%s: %s" % (type(e).__name__, traceback.extract_tb(e.__traceback__)[-1][2]), []).append((seed, kind, str(e)[:200], ""))
        except Exception as e:
            last = [x for x in traceback.extract_tb(e.__traceback__) if "interference_toolkit" in x.filename][-1:]
            wrong.setdefault("%s in %s" % (type(e).__name__, last[0].name if last else "?"), []).append((seed, kind, str(e)[:200], "%s:%s %s" % (os.path.basename(last[0].filename), last[0].lineno, last[0].line) if last else ""))
        if time.time() - t > LIMIT:
            wrong.setdefault("took long", []).append((seed, kind, "%.0f s" % (time.time() - t), ""))
    for name, seen in sorted(wrong.items(), key=lambda x: -len(x[1])):
        print("FAIL %s, %d x, such as seed %d (%s): %s   %s" % (name, len(seen), *seen[0]))
    print("%s: %d files, %d read, %d refused with a message, %d kinds of problems" % ("FAIL" if wrong else "PASS", runs, good, told, len(wrong)))
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), int(sys.argv[2])))
