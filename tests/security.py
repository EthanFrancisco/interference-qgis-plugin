"""Reads what CodeQL found: python3 tests/security.py FOLDER. Ends with 1 for a security problem of high severity, and lists the rest."""
import glob
import json
import os
import sys

bad = more = 0
for path in glob.glob(os.path.join(sys.argv[1], "**", "*.sarif"), recursive=True):
    for run in json.load(open(path, encoding="utf-8"))["runs"]:
        tool = run["tool"]
        rules = {r["id"]: r for part in [tool["driver"]] + tool.get("extensions", []) for r in part.get("rules", [])}
        for x in run["results"]:
            rule = rules.get(x.get("ruleId"), {})
            level = float(rule.get("properties", {}).get("security-severity", 0))
            where = x["locations"][0]["physicalLocation"]
            high = level >= 7 and "/tests/" not in "/" + where["artifactLocation"]["uri"]        # the tests run only here
            bad, more = bad + high, more + (not high)
            print("%s %s:%s %s (%s) %s" % ("FAIL" if high else "note", where["artifactLocation"]["uri"], where.get("region", {}).get("startLine"), x.get("ruleId"), level or rule.get("defaultConfiguration", {}).get("level"), x["message"]["text"][:200].replace("\n", " ")))
print("%s %d serious problems, %d notes" % ("FAIL" if bad else "PASS", bad, more))
sys.exit(bool(bad))
