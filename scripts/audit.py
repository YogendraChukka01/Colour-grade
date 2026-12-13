"""Check exact locked releases against PyPI advisories."""

import json
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen


def advisories(p):
    url = f"https://pypi.org/pypi/{p['name']}/{p['version']}/json"
    with urlopen(url, timeout=20) as r:
        return [
            (p["name"], v["id"])
            for v in json.load(r)["vulnerabilities"]
            if not v.get("withdrawn")
        ]


packages = [
    p
    for p in tomllib.loads(Path("uv.lock").read_text())["package"]
    if "registry" in p["source"]
]
with ThreadPoolExecutor(4) as pool:
    findings = sum(pool.map(advisories, packages), [])
print(len(packages), "releases checked. Active advisories", findings)
raise SystemExit(bool(findings))
