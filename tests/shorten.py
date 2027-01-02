"""Random clicks that found a problem are made short by themselves: which few steps are needed to see it again?

stress_run.py calls main() after a failed random_use. It repeats the steps with fewer and fewer of them, as long as the same problem
comes (the way of Zeller's "delta debugging"), and writes what is left to steps_short.txt. python3 tests/shorten.py tries the search itself."""
import os
import random
import re
import time


def problem(folder, code):
    """A short name of the first problem of a run, "" when it was good."""
    text = open(os.path.join(folder, "run.txt"), encoding="utf-8", errors="replace").read()
    found = re.search(r"^FAIL (.*(?:\n(?!PASS|FAIL|END|after:).*){0,40})", text, re.M)
    if found:
        lines = [x for x in found.group(1).split("\n") if x.strip()]
        # of an exception its last line, as the steps before it change
        line = lines[-1] if "Traceback" in found.group(1) else lines[0]
        return re.sub(r"0x[0-9a-f]+|\d+", "#", line)[:100]
    return "stopped" if code else ""


def search(steps, again, most=40, until=None):
    """The fewest steps for which again(steps) is still true, as far as it gets in most tries."""
    parts, tries = 2, 0
    while len(steps) > 1 and tries < most and (until is None or time.time() < until):
        size, smaller = max(1, -(-len(steps) // parts)), None
        # first the end alone, as what matters is mostly near it, then everything but one part
        for start in range(0, len(steps), size):
            less = steps[:start] + steps[start + size:]
            if not less or tries >= most or until is not None and time.time() > until:
                continue
            tries += 1
            if again(less):
                smaller = less
                break
        if smaller is not None:
            steps, parts = smaller, max(2, parts - 1)
        elif size == 1:
            break
        else:
            parts = min(len(steps), parts * 2)
    return steps


def main(folder, code, run, count, minutes=35):
    key, trail, n = problem(folder, code), os.path.join(folder, "steps.txt"), [0]
    done = [int(x) for x in re.findall(r"^#(\d+)$", open(trail, encoding="utf-8", errors="replace").read(), re.M)] if os.path.exists(trail) else list(range(count))

    def again(steps):
        n[0] += 1
        return run(steps, n[0]) == key
    until = time.time() + minutes * 60
    print("Looking for the fewest steps that give again: %s" % key, flush=True)
    if not done or not again(done):
        print("It did not come a second time with the same steps, so it depends on the moment.", flush=True)
        return None
    short = search(done, again, until=until)
    text = "%d of %d steps are enough, found in %d tries: T_TAKE=\"%s\"" % (len(short), len(done), n[0], " ".join(map(str, short)))
    with open(os.path.join(folder, "steps_short.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text, flush=True)
    return short


if __name__ == "__main__":
    for turn in range(200):
        R = random.Random(turn)
        total = R.randrange(2, 2500)
        needed = set(R.sample(range(total), min(total, R.randrange(1, 4))))
        tries = [0]

        def again(steps):
            tries[0] += 1
            return needed <= set(steps)
        got = search(list(range(total)), again, 200)
        if not needed <= set(got) or len(got) > len(needed):
            print("FAIL", turn, total, sorted(needed), len(got), tries)
            raise SystemExit(1)
    print("PASS the few steps that matter are found")
