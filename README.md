# Compliance as code for Cisco IOS-XE: Network as Code, OPA/Rego and OSCAL in GitLab

A GitLab pipeline that checks IOS-XE Network as Code (NaC) YAML against NIST 800-53 controls with OPA/Rego before Terraform plans or applies it. A violation blocks the pipeline and the report names the control. Full guide: [`docs/lab-guide.md`](docs/lab-guide.md).

```
nac-validate (renders model.yaml) -> opa-compliance -> nac-plan -> nac-apply (manual) -> nac-test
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
scripts/     compliance_report.py, report.py; merge_yaml.py (offline approximation only); Track B scripts remain, unused
```

## Pipeline artifacts

`opa-compliance` publishes `compliance-report/compliance.html` (verdict, per control, per device, violations; linked from the merge request as "Compliance report") and `compliance-report/junit.xml` (merge request Tests tab).

## Run the gate

In the pipeline, `nac-validate` renders the merged data model to `model.yaml` (the Terraform utils provider does the merge; no device is contacted) and `opa-compliance` evaluates that file with OPA, which reads YAML directly.

Locally, with Terraform, `nac-cli` and access to the module repository (see `ios-xe-netascode` for a local backend override):

```bash
nac init && nac validate          # writes model.yaml
opa test policy/ -v
opa eval --format json -i model.yaml -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json model.yaml compliance-report
```

Without Terraform, `python3 scripts/merge_yaml.py data > model.json` approximates the merge (no defaults, templates or variables) and can replace `model.yaml` above.

## Status

Run locally: the Rego tests, OPA and the report on a rendered `model.yaml` from the reference repo, and on `merge_yaml.py` output for `data/` (blocks the shipped data, passes after the fix in the guide). Not run: the GitLab pipeline, `nac validate/plan/apply/test` from this repo, and the Rego against a fresh render of this repo's `data/`.

The earlier two-track guide (OPA and Kyverno, with running-config checks) is kept in `docs/lab-guide-legacy-two-track.md`.
