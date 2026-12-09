# CLAUDE.md

Context for continuing this project from any machine.

## What this is

A beginner lab that shows compliance as code for Cisco IOS-XE inside a GitLab pipeline, aligned with the OSCAL Compass / CNCF approach. It will be demoed to industry customers, so keep it simple, consistent and honest about what is verified.

**Current scope: Track A only (OPA/Rego).** Standard IOS-XE Network as Code `data/*.nac.yaml` is deployed with the `nac-iosxe` Terraform module. A pipeline gate runs OPA/Rego on the data before `nac-plan`, blocks on any violation, and publishes an HTML report and JUnit as artifacts. Controls AC-8, AC-17, AU-8, AU-12.

Track B (Kyverno on Cisco Virtual Kubelet `CiscoDevice`), the kyverno-json example and the running-config state check are **parked**: their files remain (`kyverno/`, `kyverno-json/`, `examples/cvk`, related scripts, `oscal/component-definition-cvk.json`) but the pipeline and the guide no longer use them. The old guide is `docs/lab-guide-legacy-two-track.md`.

Pipeline: `nac-validate -> opa-compliance -> nac-plan -> nac-apply (manual, default branch) -> nac-test`. Layout copied from `~/dev/ios-xe-netascode`.

## Layout

```
data/         IOS-XE *.nac.yaml (inventory + RT1-RT3 config, deliberately weak baseline)
main.tf, versions.tf, nac.yaml, schema/, tests/   Terraform + nac-cli setup, as in ios-xe-netascode
policy/       Rego rules and tests
oscal/        component definitions (iosxe used)
scripts/      merge_yaml.py, compliance_report.py (HTML + JUnit), report.py (text, imported by compliance_report)
examples/     older sample inputs (iosxe good/bad, state, cvk)
.gitlab-ci.yml  OPA gate job: opa-compliance
```

## How the glue works

Policies know only rule IDs (Rego rule names, Kyverno rule names). Each OSCAL `implemented-requirement` has a `rule-id` prop, and `report.py` joins them. It reports a mapping problem if a policy rule has no OSCAL entry, or the reverse. This custom prop (`https://example.com/ns/oscal/pipeline`) is not the namespace Trestle/C2P read; aligning to it is a known next step.

## Commands

```bash
opa test policy/ -v                       # 11 tests, passing
python3 scripts/merge_yaml.py data > merged-model.json
opa eval --format json -i merged-model.json -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json merged-model.json compliance-report
```

Use the repo venv (`source bin/activate`) for PyYAML.

## Status

**Run:** the 11 Rego tests; merge, OPA and report on `data/` (blocks with 15 violations, exit 1); the same on a remediated copy (passes, exit 0); the HTML and JUnit outputs are generated and the JUnit parses.

**Not run:** the GitLab pipeline (`expose_as`, junit upload, the `opa` runner image via `OPA_CI_IMAGE`), and `nac validate/plan/apply/test` from this repo. Known weak points:

- The gate merges with `merge_yaml.py`, which does not resolve NaC templates, variables or inheritance, so rules see the data as written, not module defaults. See next step 6 about the utils provider merge.
- All NIST control mappings are drafts for a compliance team to confirm.
- `data/` has plaintext lab passwords from the reference repo.

## Decisions to keep

- Use only Network as Code keys confirmed in the docs at netascode.cisco.com. Do not add unconfirmed rules to the live path.
- OPA is used directly; no first-party OSCAL Compass OPA plugin was found. C2P documents Kyverno, OCM and Auditree.
- Do not claim anything works until it has been run. Say plainly what is unverified.
- The lab runs on a Cisco dCloud lab PC that learners connect to from their workstations.

## Related

- The lab guide is `docs/lab-guide.md`, rewritten for the Track A pipeline. The old Claude Doc (https://claude.ai/artifact/8XHQxxhadcx8vG5cLo3CTn) still holds the previous two-track guide and is out of date.
- The executive slide deck is a separate artifact; it predates this rewrite and has not been updated.

## Next steps

1. Dry-run everything on the dCloud lab PC and fix what breaks.
2. Mirror the repo to a GitLab project and run the pipeline.
3. Use Trestle/C2P property names; split vendor claim and validation checks.
4. Emit OSCAL Assessment Results instead of a text report.
5. Parked: running-config state check (post-apply drift job) and Track B (Kyverno on CVK). Restore from `docs/lab-guide-legacy-two-track.md` and `scripts/` when needed.
6. Amend the lab guide (`docs/lab-guide.md` and its Claude Doc source) for the merge step. The lab will use the utils provider's merge output (`utils_yaml_merge`) instead of `scripts/merge_yaml.py`. Until then the pipeline, guide and scripts use `merge_yaml.py`. Before switching: confirm the provider's output format (believed to be YAML, which `opa eval -i` can read, so the JSON conversion may be unnecessary), and compare its output with `merge_yaml.py` on `data/` (list and same-`name` merging, `!env` tags). Keep `merge_yaml.py` as a fallback. Update README, this file and `.gitlab-ci.yml` to match.
