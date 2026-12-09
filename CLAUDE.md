# CLAUDE.md

Context for continuing this project from any machine.

## What this is

A beginner lab that shows compliance as code for Cisco IOS-XE inside a GitLab pipeline, aligned with the OSCAL Compass / CNCF approach. It will be demoed to industry customers, so keep it simple, consistent and honest about what is verified.

**Current scope: Track A only (OPA/Rego).** Standard IOS-XE Network as Code `data/*.nac.yaml` is deployed with the `nac-iosxe` Terraform module. A pipeline gate runs OPA/Rego on the data before `nac-plan`, blocks on any violation, and publishes an HTML report and JUnit as artifacts. Controls AC-8, AC-17, AU-8, AU-12.

Track B (Kyverno on Cisco Virtual Kubelet `CiscoDevice`), the kyverno-json example and the running-config state check are **parked**: their files remain (`kyverno/`, `kyverno-json/`, `examples/cvk`, related scripts, `oscal/component-definition-cvk.json`) but the pipeline and the guide no longer use them. The old guide is `docs/lab-guide-legacy-two-track.md`.

Pipeline: `nac-validate (renders model.yaml via a targeted apply of the module's model file) -> opa-compliance (OPA reads model.yaml) -> nac-plan -> nac-apply (manual, default branch) -> nac-test`. Layout copied from `~/dev/ios-xe-netascode`.

## Layout

```
data/         IOS-XE *.nac.yaml (inventory + RT1-RT3 config, deliberately weak baseline)
main.tf, versions.tf, nac.yaml, schema/, tests/   Terraform + nac-cli setup, as in ios-xe-netascode
policy/       Rego rules and tests
oscal/        component definitions (iosxe used)
scripts/      compliance_report.py (HTML + JUnit), report.py (text, imported by it); merge_yaml.py is an offline approximation only
examples/     older sample inputs (iosxe good/bad, state, cvk)
.gitlab-ci.yml  OPA gate job: opa-compliance
```

## How the glue works

Policies know only rule IDs (Rego rule names, Kyverno rule names). Each OSCAL `implemented-requirement` has a `rule-id` prop, and `report.py` joins them. It reports a mapping problem if a policy rule has no OSCAL entry, or the reverse. This custom prop (`https://example.com/ns/oscal/pipeline`) is not the namespace Trestle/C2P read; aligning to it is a known next step.

## Commands

```bash
opa test policy/ -v                       # 11 tests, passing
nac init && nac validate                  # renders model.yaml (needs terraform + module access)
opa eval --format json -i model.yaml -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json model.yaml compliance-report
```

Use the repo venv (`source bin/activate`) for PyYAML.

## Status

**Run:** the 11 Rego tests; OPA reads a rendered `model.yaml` (from `~/dev/ios-xe-netascode`, stale: no VTY lines) directly; with `merge_yaml.py` standing in for the render, the report blocks `data/` with 15 violations (exit 1) and passes on a remediated copy (exit 0); the HTML and JUnit outputs are generated and the JUnit parses.

**Not run:** the GitLab pipeline (`access: developer`, `expose_as`, junit upload, `model.yaml` passing between jobs, the `opa` runner image via `OPA_CI_IMAGE`); `nac validate/plan/apply/test` from this repo; the Rego on a fresh render of this repo's `data/` (module defaults could change results). Known weak points:

- `model.yaml` holds plaintext lab passwords from `data/`, so it is a short-lived, developer-only artifact. Keep it out of the report artifacts.
- The validate job's targeted render writes to Terraform state; `nac-plan` may show the model file as a pending add because it runs in a fresh container (same as the reference pipeline).
- All NIST control mappings are drafts for a compliance team to confirm.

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
6. Done in the pipeline and guide: the gate uses the utils provider's merged output (`model.yaml`). Remaining: confirm on a real run that the rules and the Part 4 exercise give the same results on the fresh render as on the `merge_yaml.py` stand-in, then update the Claude Doc copy of the guide.
