"""Which QGIS versions there are to test with: python3 tests/qgis_versions.py  ->  {"linux": {version: image}, "windows": {version: installer}}

Linux from the images of the QGIS project on Docker Hub, Windows from the list of installers of qgis.org. Of each minor version the
newest patch. New versions of QGIS come in by themselves; without an answer the last known list is used."""
import json
import re
import sys
import urllib.request

KNOWN = {"3.10": "release-3_10", "3.16": "release-3_16", "3.18": "release-3_18", "3.20": "release-3_20", "3.22": "3.22.16", "3.24": "final-3_24_3", "3.26": "3.26.3",
         "3.28": "final-3_28_15", "3.30": "final-3_30_3", "3.32": "final-3_32_3", "3.34": "3.34.15", "3.36": "3.36.3", "3.38": "3.38.3", "3.40": "3.40.15",
         "3.42": "3.42.3", "3.44": "3.44.17", "4.0": "4.0.3", "4.2": "4.2.3", "4.4": "4.4.1"}
INSTALLERS = "https://download.osgeo.org/qgis/windows/"
LOWEST = (3, 10)


def ask(url, **headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as f:
        return f.read().decode("utf-8", "replace")


def minor(v):
    return tuple(int(x) for x in v.split(".")[:2])


def linux():
    found = {}
    token = json.loads(ask("https://auth.docker.io/token?service=registry.docker.io&scope=repository:qgis/qgis:pull"))["token"]
    for tag in json.loads(ask("https://registry-1.docker.io/v2/qgis/qgis/tags/list?n=2000", Authorization="Bearer " + token))["tags"]:
        m = re.fullmatch(r"(?:final-)?(\d+)[._](\d+)[._](\d+)", tag)
        if m:
            v = tuple(map(int, m.groups()))
            if v[:2] >= LOWEST and v[1] % 2 == 0 and v >= found.get(v[:2], ((0,), ""))[0]:
                found[v[:2]] = (v, tag)
    return {"%d.%d" % k: "qgis/qgis:" + tag for k, (_v, tag) in sorted(found.items())}


def windows():
    found = {}
    for name, *v in re.findall(r'href="(QGIS-OSGeo4W-(\d+)\.(\d+)\.(\d+)-(\d+)\.msi)"', ask(INSTALLERS)):
        v = tuple(map(int, v))
        if v[:2] >= LOWEST and v[1] % 2 == 0 and v > found.get(v[:2], ((0,), ""))[0]:
            found[v[:2]] = (v, name)
    return {"%d.%d" % k: name for k, (_v, name) in sorted(found.items())}


def versions():
    out = {}
    for name, ask_for, known in (("linux", linux, {k: "qgis/qgis:" + v for k, v in KNOWN.items()}), ("windows", windows, {})):
        try:
            out[name] = ask_for() or known
        except (OSError, ValueError, KeyError) as e:
            print("No list for %s: %s" % (name, e), file=sys.stderr)
            out[name] = known
    return out


if __name__ == "__main__":
    print(json.dumps(versions(), indent=1))
