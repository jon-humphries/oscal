#!/usr/bin/env python3
"""Run a kyverno-json policy on each flattened device and print the summary report.py reads.

Usage: kyverno_json_check.py <policy.yaml> <device-json-dir>   (summary JSON on stdout)

Uses `kyverno json scan` from the Kyverno CLI (experimental, needs KYVERNO_EXPERIMENTAL=true).
Set KYVERNO_JSON_CMD to use the standalone `kyverno-json scan` instead.
A line like '- <policy> / <rule> /  FAILED: <message>' is one violation; the device is the file name.
Needs PyYAML.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

import yaml

LINE = re.compile(r"^-\s+(?P<policy>\S+)\s+/\s+(?P<rule>\S+)\s+/\s+(?P<status>[A-Z]+)(?::\s*(?P<msg>.*))?$")


def rules_from_policy(path):
    rules = set()
    for doc in yaml.safe_load_all(open(path)):
        if doc and doc.get("kind") == "ValidatingPolicy":
            rules |= {r["name"] for r in doc["spec"].get("rules", [])}
    return rules


def violations_from_output(text, device):
    out = []
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m and m.group("status") == "FAILED":
            out.append({"rule": m.group("rule"), "resource": device, "message": m.group("msg") or ""})
    return out


def scan(policy, payload):
    cmd = os.environ.get("KYVERNO_JSON_CMD", "kyverno json scan").split()
    env = dict(os.environ, KYVERNO_EXPERIMENTAL="true")
    r = subprocess.run(cmd + ["--payload", str(payload), "--policy", policy], capture_output=True, text=True, env=env)
    return r.stdout + r.stderr


def main(policy, folder):
    violations = []
    for p in sorted(pathlib.Path(folder).glob("*.json")):
        violations += violations_from_output(scan(policy, p), p.stem)
    summary = {"rules": sorted(rules_from_policy(policy)), "violations": violations}
    json.dump({"result": [{"expressions": [{"value": summary}]}]}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
