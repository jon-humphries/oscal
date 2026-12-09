#!/usr/bin/env python3
"""Turn a Kyverno policy report (JSON) into the summary shape that report.py reads.

Usage: kyverno_to_summary.py <policy.yaml> <kyverno-report.json>   (writes JSON to stdout)

Rule IDs = the rule names in the policy file. A result of "fail" or "error" becomes a violation.
Any text before the first '{' in the report file (banner lines) is ignored.
Needs PyYAML.
"""
import json
import sys

import yaml


def rules_from_policy(path):
    rules = set()
    with open(path) as f:
        for doc in yaml.safe_load_all(f):
            if doc and doc.get("kind") in ("ClusterPolicy", "Policy"):
                rules |= {r["name"] for r in doc["spec"].get("rules", [])}
    return rules


def results_from_report(path):
    text = open(path).read()
    start = text.find("{")
    if start == -1:
        return []
    data = json.loads(text[start:])
    reports = data if isinstance(data, list) else [data]
    out = []
    for rep in reports:
        out.extend(rep.get("results", []))
    return out


def main(policy_path, report_path):
    rules = rules_from_policy(policy_path)
    violations = []
    for r in results_from_report(report_path):
        if r.get("result") in ("fail", "error"):
            res = (r.get("resources") or [{}])[0]
            name = f'{res.get("namespace", "")}/{res.get("name", "?")}'.lstrip("/")
            violations.append(
                {"rule": r.get("rule"), "resource": name, "message": r.get("message", "")}
            )
    summary = {"rules": sorted(rules), "violations": violations}
    json.dump({"result": [{"expressions": [{"value": summary}]}]}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
