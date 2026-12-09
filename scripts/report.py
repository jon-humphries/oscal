#!/usr/bin/env python3
"""Join OPA results with an OSCAL component definition and print a per-control report.

Usage: report.py <opa-output.json> <component-definition.json>

Rules in requirements marked with the prop rule-status=planned are shown as PLANNED and are not
expected to exist in Rego yet. Exit code 1 if any rule fails or if Rego and OSCAL disagree.
Standard library only.
"""
import json
import sys


def load(path):
    with open(path) as f:
        return json.load(f)


def oscal_rules(cd):
    """Return ({rule_id: control_id}, {planned rule ids}) from the component definition."""
    mapping, planned = {}, set()
    for comp in cd["component-definition"].get("components", []):
        for impl in comp.get("control-implementations", []):
            for req in impl.get("implemented-requirements", []):
                props = req.get("props", [])
                is_planned = any(
                    p.get("name") == "rule-status" and p.get("value") == "planned" for p in props
                )
                for prop in props:
                    if prop.get("name") == "rule-id":
                        mapping[prop["value"]] = req["control-id"]
                        if is_planned:
                            planned.add(prop["value"])
    return mapping, planned


def main(opa_path, cd_path):
    summary = load(opa_path)["result"][0]["expressions"][0]["value"]
    rego_rules = set(summary["rules"])
    violations = summary["violations"]
    mapping, planned = oscal_rules(load(cd_path))

    problems = []
    for rule in sorted(rego_rules - set(mapping)):
        problems.append(f"Rego rule '{rule}' is not mapped to a control in OSCAL")
    for rule in sorted(set(mapping) - planned - rego_rules):
        problems.append(f"OSCAL names rule '{rule}' but no Rego rule implements it")

    failing_rules = {v["rule"] for v in violations}
    print(f"{'CONTROL':<10}{'RULE':<28}RESULT")
    for rule, control in sorted(mapping.items(), key=lambda kv: (kv[1], kv[0])):
        if rule in failing_rules:
            status = "FAIL"
        elif rule in planned and rule not in rego_rules:
            status = "planned"
        else:
            status = "pass"
        print(f"{control:<10}{rule:<28}{status}")

    if violations:
        print("\nViolations:")
        for v in sorted(violations, key=lambda v: (mapping.get(v["rule"], "unmapped"), v["resource"])):
            print(f"  [{mapping.get(v['rule'], 'unmapped')}] {v['resource']}: {v['message']}")
    if problems:
        print("\nMapping problems:")
        for p in problems:
            print(f"  {p}")

    return 1 if violations or problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
