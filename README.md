# Compliance as code for Cisco IOS-XE: Network as Code, OPA/Rego and OSCAL in GitLab

A GitLab pipeline that checks IOS-XE Network as Code (NaC) YAML against NIST 800-53 controls with OPA/Rego before Terraform plans or applies it. A violation blocks the pipeline and the report names the control. Full guide: [`docs/lab-guide.md`](docs/lab-guide.md).

```
nac-validate -> opa-compliance -> nac-plan -> nac-apply (manual) -> nac-test
```

| Control | Rule | Policy |
|---|---|---|
| AC-8 | `iosxe_login_banner` | `policy/iosxe.rego` |
| AC-17 | `iosxe_vty_ssh_only` | |
| AU-8 | `iosxe_ntp_servers` | |
| AU-12 | `iosxe_logging_remote` | |

All control mappings are drafts. Have your compliance team confirm them.

## Layout

```
data/        IOS-XE *.nac.yaml: inventory (devices.nac.yaml) and per-router configuration
main.tf      nac-iosxe Terraform module, GitLab-managed state
nac.yaml     nac-cli config; schema/ holds the validation schema and rules; tests/ the nac-test templates
policy/      Rego rules and tests
oscal/       component definitions (iosxe is used; cvk belongs to the unused Track B)
scripts/     merge_yaml.py, compliance_report.py, report.py (Track B scripts remain, unused)
```

## Pipeline artifacts

`opa-compliance` publishes `compliance-report/compliance.html` (verdict, per control, per device, violations; linked from the merge request as "Compliance report") and `compliance-report/junit.xml` (merge request Tests tab).

## Run the gate locally

Needs Python 3 with PyYAML and `opa` 1.x.

```bash
opa test policy/ -v
python3 scripts/merge_yaml.py data > merged-model.json
opa eval --format json -i merged-model.json -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json merged-model.json compliance-report
```

## Status

Run locally: the Rego tests, merge, OPA evaluation and report generation (blocks the shipped data, passes after the fix in the guide). Not run: the GitLab pipeline, and `nac validate/plan/apply/test` from this repo.

The earlier two-track guide (OPA and Kyverno, with running-config checks) is kept in `docs/lab-guide-legacy-two-track.md`.
