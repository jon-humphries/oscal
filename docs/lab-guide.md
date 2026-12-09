# Lab Guide: Compliance as Code in a GitLab pipeline for Cisco IOS-XE

Track A: Network as Code, OPA/Rego and OSCAL. Level: beginner.

> Track B (Kyverno and Cisco Virtual Kubelet) is not part of this version of the guide. The earlier two-track guide is kept in `docs/lab-guide-legacy-two-track.md`.

## Overview

You will change IOS-XE Network as Code (NaC) YAML, commit it, and watch a GitLab pipeline either block the change or let it through to Terraform. The pipeline names the NIST 800-53 control each failure breaks and publishes a visual report.

```
git commit -> nac-validate -> opa-compliance -> nac-plan -> nac-apply (manual) -> nac-test
                              ^ blocks here: a violation stops the pipeline before Terraform runs
```

| Piece | What it does |
| --- | --- |
| `data/*.nac.yaml` | The desired state of the routers, standard IOS-XE Network as Code |
| `main.tf` + the `nac-iosxe` Terraform module | Turns that YAML into IOS-XE resources and pushes them over NETCONF |
| `policy/iosxe.rego` | Four rules, run by OPA, that judge the YAML before anything is deployed |
| `oscal/component-definition-iosxe.json` | Links each rule ID to a NIST control (a draft mapping for your compliance team to confirm) |
| `scripts/compliance_report.py` | Joins results to controls and writes the HTML and JUnit artifacts |

By the end you can explain why the check runs before `terraform plan`, read the compliance report, and fix a blocked change.

**You need:** a GitLab project with a runner, CI/CD variables `IOSXE_USERNAME` and `IOSXE_PASSWORD` (masked), a runner image that has `opa` 1.x, python3 and PyYAML (set `OPA_CI_IMAGE` if it is not the default), and the Catalyst 8000v routers RT1 to RT3 from `data/devices.nac.yaml` (change the management IPs to yours). The runner must also be able to reach the Terraform module repository named in `main.tf`.

## Part 1: The repository

| Path | Purpose |
| --- | --- |
| `data/devices.nac.yaml` | Inventory: device name and management `host` (NETCONF, port 830) |
| `data/rt1..3.nac.yaml` | Configuration of each router. This is a deliberately weak baseline: Telnet on the VTY lines, no banner, no NTP, no remote syslog |
| `main.tf`, `versions.tf` | The `nac-iosxe` module and GitLab-managed Terraform state |
| `nac.yaml`, `schema/` | `nac-cli` configuration, schema and semantic rules for `nac validate` |
| `tests/templates/` | `nac test` checks run after apply |
| `policy/` | Rego rules and their unit tests |
| `oscal/` | OSCAL component definitions (`component-definition-cvk.json` belongs to the unused Track B) |
| `scripts/` | `merge_yaml.py`, `compliance_report.py`, `report.py` |

NaC data is ordinary YAML split over many files. Nothing in `data/` is converted by hand: the pipeline merges the files itself (Part 2).

## Part 2: The pipeline

Pipelines run on merge requests and on the default branch. `nac-apply` is manual and only on the default branch.

| Stage | Job | What it does |
| --- | --- | --- |
| validate | `nac-validate` | Schema and semantic checks of the NaC data (`nac validate`) |
| compliance | `opa-compliance` | The gate. Runs `opa test`, merges `data/` to `merged-model.json`, runs the Rego, writes the report. Exits 1 on any violation |
| plan | `nac-plan` | `terraform plan` through `nac plan`, saved as an artifact |
| apply | `nac-apply` | Applies the saved plan. Manual, default branch only |
| test | `nac-test` | Verifies the deployed devices |

**Why the gate is before plan.** A change that breaks a control never reaches Terraform, so nobody can approve and apply it by mistake. `nac-validate` answers "is this valid NaC?". `opa-compliance` answers "is it allowed?".

**Why there is a merge step.** The Rego reads one document with `iosxe.global`, `iosxe.device_groups` and `iosxe.devices`, but NaC data is spread over many files, and `opa eval` takes one input. `merge_yaml.py` combines the files and writes the result as `merged-model.json`. OPA can read YAML itself; the merge is the point, not the format.

**Reading the result.** Open the job's *Browse* artifacts page, or the *Compliance report* link on the merge request, and open `compliance.html`. It shows the verdict, a result per control, a device by control grid, and every violation with its message. `junit.xml` appears in the merge request's Tests tab, one test case per rule and device.

## Part 3: Controls, rules and the report

The policy knows only rule IDs. OSCAL holds the link to the control, as a `rule-id` property on each `implemented-requirement`.

| Control | Rule ID | The rule fails when |
| --- | --- | --- |
| AC-8 | `iosxe_login_banner` | No login banner at global, group or device level |
| AC-17 | `iosxe_vty_ssh_only` | A VTY line allows Telnet (`transport_input_all` or `telnet`) |
| AU-8 | `iosxe_ntp_servers` | No NTP server is defined |
| AU-12 | `iosxe_logging_remote` | No remote syslog host is defined |

A setting counts if it appears at any of three levels: `iosxe.global`, an `iosxe.device_groups` entry the device belongs to, or the device itself. The report also fails if a Rego rule has no OSCAL entry, or OSCAL names a rule that Rego does not implement. All control mappings are drafts.

Rules are tested with `opa test policy/ -v`. Open `policy/iosxe_test.rego` and read how each test builds a small input and states what should be reported.

## Part 4: Break it, read the report, fix it

1. Create a branch and open a merge request without changing anything. `opa-compliance` fails, because the routers start with a weak baseline. The report shows 15 violations: Telnet on two VTY ranges per router, and no banner, NTP or syslog on any of the three.
2. Add `data/global.nac.yaml` so every router inherits the settings:

```yaml
---
iosxe:
  global:
    configuration:
      ntp:
        servers:
          - ip: 129.6.15.28
            prefer: true
      logging:
        hosts:
          - ip: 192.168.5.24
            transport_udp_ports:
              - 514
      banner:
        login: "Authorised use only. Activity is monitored."
```

3. In `data/rt1.nac.yaml`, `rt2.nac.yaml` and `rt3.nac.yaml`, replace `transport_input_all: true` with the following, in both VTY ranges:

```yaml
              transport_input:
                - ssh
```

4. Commit and push. `opa-compliance` passes, and `nac-plan` runs. The report shows PASSED, and the merge request is clear to merge.
5. Optional: break one rule again and confirm that only that control fails, only on the right device.

**Check yourself:** why did the single `global.nac.yaml` fix three rules on all three routers, while Telnet had to be fixed in each router file? (Answer: banner, NTP and syslog are "must exist" rules, and a setting at global level satisfies every device. The Telnet rule is a "must not exist" rule, and it flags Telnet wherever it is written, so it has to be removed from each router's own configuration.)

## Part 5: Run the checks locally

The same steps the `opa-compliance` job runs. Needs Python 3 with PyYAML and `opa` 1.x.

```bash
opa test policy/ -v
python3 scripts/merge_yaml.py data > merged-model.json
opa eval --format json -i merged-model.json -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json merged-model.json compliance-report
open compliance-report/compliance.html
```

The last script prints the per-control table and exits 1 if anything fails.

## What is verified and what is not

**Run and confirmed:** the 11 Rego tests pass; the merge, `opa eval` and report steps block the shipped RT1 to RT3 data with 15 violations (exit 1), and pass after the fix in Part 4 (exit 0); the HTML and JUnit files are generated and the JUnit parses.

**Not yet run:** the GitLab pipeline itself (including `expose_as`, the JUnit upload and the `opa` runner image), `nac validate`, `nac plan`, `nac apply` and `nac test` from this repository, and the Terraform module access from the runner.

**Known limits:**

- `merge_yaml.py` does not resolve NaC templates, variables or inheritance. The rules see what is written in `data/`, not defaults the module adds later.
- Only four rules exist, and the NIST mappings are drafts.
- The data contains plaintext lab passwords. Do not copy it to production.
- The device state (running-config) check from the earlier guide is not in this version.
