#!/usr/bin/env python3
"""Turn an OPA result into pipeline artifacts: HTML report, JUnit XML and a text summary.

Usage: compliance_report.py <opa-result.json> <component-definition.json> <model.yaml|json> <outdir>

Writes <outdir>/compliance.html and <outdir>/junit.xml, prints the per-control text report,
and exits 1 if any rule fails or if Rego and OSCAL disagree. Needs PyYAML (the model is the
YAML that `nac validate` renders; JSON also works).
"""
import html
import json
import pathlib
import sys
import xml.etree.ElementTree as ET

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from report import load, oscal_rules  # noqa: E402

CSS = """
:root{--bg:#fff;--fg:#1b1f23;--mut:#586069;--line:#d0d7de;--ok:#1a7f37;--bad:#cf222e;--plan:#9a6700}
@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--mut:#8b949e;--line:#30363d;--ok:#3fb950;--bad:#f85149;--plan:#d29922}}
body{font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:24px;max-width:960px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px}.mut{color:var(--mut)}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid var(--line);padding:6px 10px;text-align:left}
.banner{padding:12px 16px;border-radius:6px;border:1px solid var(--line);border-left:6px solid var(--ok);margin:16px 0}
.banner.fail{border-left-color:var(--bad)}.pass{color:var(--ok);font-weight:600}.fail{color:var(--bad);font-weight:600}
.planned{color:var(--plan);font-weight:600}td.c{text-align:center}code{font-size:13px}
"""


def evaluate(opa_path, cd_path, model_path):
    summary = load(opa_path)["result"][0]["expressions"][0]["value"]
    rego_rules, violations = set(summary["rules"]), summary["violations"]
    mapping, planned = oscal_rules(load(cd_path))
    devices = [d["name"] for d in (yaml.safe_load(open(model_path)) or {}).get("iosxe", {}).get("devices", [])]
    problems = [f"Rego rule '{r}' is not mapped to a control in OSCAL" for r in sorted(rego_rules - set(mapping))]
    problems += [f"OSCAL names rule '{r}' but no Rego rule implements it"
                 for r in sorted(set(mapping) - planned - rego_rules)]
    failing = {(v["rule"], v["resource"]) for v in violations}
    return mapping, planned, rego_rules, devices, violations, failing, problems


def rule_status(rule, rego_rules, planned, failing_rules):
    if rule in failing_rules:
        return "fail"
    return "planned" if rule in planned and rule not in rego_rules else "pass"


def build_html(mapping, planned, rego_rules, devices, violations, failing, problems):
    e = html.escape
    failing_rules = {r for r, _ in failing}
    rules = sorted(mapping.items(), key=lambda kv: (kv[1], kv[0]))
    n_fail = len(failing_rules)
    cls, verdict = ("fail", f"BLOCKED: {len(violations)} violation(s) across {n_fail} rule(s)") if (violations or problems) \
        else ("", "PASSED: all rules satisfied")
    out = [f"<!doctype html><html lang=en><meta charset=utf-8><title>IOS-XE compliance report</title><style>{CSS}</style>",
           "<h1>IOS-XE compliance report</h1><div class=mut>Network as Code data checked with OPA/Rego, mapped to NIST SP 800-53 rev5 (draft mapping)</div>",
           f"<div class='banner {cls}'><b>{e(verdict)}</b></div>", "<h2>By control</h2>",
           "<table><tr><th>Control<th>Rule<th>Result<th>Violations</tr>"]
    for rule, control in rules:
        st = rule_status(rule, rego_rules, planned, failing_rules)
        n = sum(1 for v in violations if v["rule"] == rule)
        out.append(f"<tr><td>{e(control.upper())}<td><code>{e(rule)}</code><td class={st}>{st.upper()}<td>{n}</tr>")
    out.append("</table><h2>By device</h2><table><tr><th>Device" + "".join(f"<th class=c>{e(c.upper())}" for _, c in rules) + "</tr>")
    for dev in devices:
        cells = "".join(
            "<td class='c fail'>FAIL" if (r, dev) in failing else "<td class='c pass'>pass" for r, _ in rules)
        out.append(f"<tr><td>{e(dev)}{cells}</tr>")
    out.append("</table><h2>Violations</h2>")
    if violations:
        out.append("<table><tr><th>Control<th>Device<th>Message</tr>")
        for v in sorted(violations, key=lambda v: (mapping.get(v["rule"], "~"), v["resource"], v["message"])):
            out.append(f"<tr><td>{e(mapping.get(v['rule'], 'unmapped').upper())}<td>{e(v['resource'])}<td>{e(v['message'])}</tr>")
        out.append("</table>")
    else:
        out.append("<p class=mut>None.</p>")
    if problems:
        out.append("<h2>Mapping problems</h2><ul>" + "".join(f"<li>{e(p)}" for p in problems) + "</ul>")
    return "".join(out)


def build_junit(mapping, rego_rules, devices, violations, failing, problems):
    cases = [(r, d) for r in sorted(rego_rules) for d in devices]
    suite = ET.Element("testsuite", name="iosxe-opa-compliance", tests=str(len(cases) + len(problems)),
                       failures=str(len(failing) + len(problems)))
    msgs = {(v["rule"], v["resource"]): [] for v in violations}
    for v in violations:
        msgs[(v["rule"], v["resource"])].append(v["message"])
    for rule, dev in cases:
        tc = ET.SubElement(suite, "testcase", classname=f"{mapping.get(rule, 'unmapped')}.{rule}", name=dev)
        if (rule, dev) in failing:
            f = ET.SubElement(tc, "failure", message=msgs[(rule, dev)][0])
            f.text = "\n".join(msgs[(rule, dev)])
    for p in problems:
        ET.SubElement(ET.SubElement(suite, "testcase", classname="oscal-mapping", name=p), "failure", message=p)
    return ET.tostring(suite, encoding="unicode", xml_declaration=True)


def main(opa_path, cd_path, model_path, outdir):
    data = evaluate(opa_path, cd_path, model_path)
    mapping, planned, rego_rules, devices, violations, failing, problems = data
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "compliance.html").write_text(build_html(*data))
    (out / "junit.xml").write_text(build_junit(mapping, rego_rules, devices, violations, failing, problems))
    failing_rules = {r for r, _ in failing}
    print(f"{'CONTROL':<10}{'RULE':<28}RESULT")
    for rule, control in sorted(mapping.items(), key=lambda kv: (kv[1], kv[0])):
        print(f"{control:<10}{rule:<28}{rule_status(rule, rego_rules, planned, failing_rules)}")
    for v in sorted(violations, key=lambda v: (mapping.get(v["rule"], "~"), v["resource"])):
        print(f"  [{mapping.get(v['rule'], 'unmapped')}] {v['resource']}: {v['message']}")
    for p in problems:
        print(f"  mapping problem: {p}")
    return 1 if violations or problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
