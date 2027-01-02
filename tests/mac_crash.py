"""Makes a crash report of macOS short: python3 tests/mac_crash.py FILE.ips. The thread that crashed first, then the others."""
import json
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
report = json.loads(text.split("\n", 1)[1])
images = [x.get("name") or "?" for x in report.get("usedImages", [])]
print("Fatal: %s %s %s" % (report.get("exception"), report.get("termination"), report.get("asi")))
for n, thread in sorted(enumerate(report.get("threads", [])), key=lambda x: not x[1].get("triggered")):
    print("thread %d %s %s" % (n, "CRASHED" if thread.get("triggered") else "", thread.get("name") or thread.get("queue") or ""))
    for f in thread.get("frames", [])[:60 if thread.get("triggered") else 8]:
        print("   %s  %s" % (images[f["imageIndex"]] if f.get("imageIndex", -1) < len(images) else "?", f.get("symbol") or hex(f.get("imageOffset", 0))))
