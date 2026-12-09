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
| `scripts/` | `compliance_report.py`, `report.py`; `merge_yaml.py` is an offline approximation only |

NaC data is ordinary YAML split over many files. Nothing in `data/` is converted by hand: the Terraform module merges the files and applies its defaults, and the pipeline exports the result (Part 2).

## Part 2: The pipeline

Pipelines run on merge requests and on the default branch. `nac-apply` is manual and only on the default branch.

| Stage | Job | What it does |
| --- | --- | --- |
| validate | `nac-validate` | Renders the merged data model to `model.yaml` (a targeted `terraform apply` of the module's model file only; no device is touched), then runs schema and semantic checks (`nac validate`) |
| compliance | `opa-compliance` | The gate. Runs `opa test`, evaluates the Rego on `model.yaml`, writes the report. Exits 1 on any violation |
| plan | `nac-plan` | `terraform plan` through `nac plan`, saved as an artifact |
| apply | `nac-apply` | Applies the saved plan. Manual, default branch only |
| test | `nac-test` | Verifies the deployed devices |

**Why the gate is before plan.** A change that breaks a control never reaches Terraform, so nobody can approve and apply it by mistake. `nac-validate` answers "is this valid NaC?". `opa-compliance` answers "is it allowed?".

**Where the merged data comes from.** NaC data is spread over many files, and `opa eval` takes one input. The Terraform utils provider, inside the `nac-iosxe` module, merges the files and applies the module defaults. `nac validate` exports that result as `model.yaml` before anything is deployed, and OPA reads the YAML directly, so no conversion is needed. The rules therefore judge the same data Terraform would push. `model.yaml` can contain secrets from `data/`, so `nac-validate` keeps it for one day and limits access to Developers and above. The compliance report does not include it.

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

The same steps as the pipeline. Needs Terraform, `nac-cli`, `opa` 1.x, Python 3 with PyYAML, and access to the module repository named in `main.tf`. Add a `backend_override.tf` with `terraform { backend "local" {} }` to avoid GitLab state.

```bash
nac init && nac validate          # renders model.yaml, then validates
opa test policy/ -v
opa eval --format json -i model.yaml -d policy/iosxe.rego "data.nac.iosxe.summary" > opa-result.json
python3 scripts/compliance_report.py opa-result.json oscal/component-definition-iosxe.json model.yaml compliance-report
open compliance-report/compliance.html
```

The last script prints the per-control table and exits 1 if anything fails. Without Terraform, `python3 scripts/merge_yaml.py data > model.json` approximates the merge, without defaults, templates or variables, and can replace `model.yaml`.

## What is verified and what is not

**Run and confirmed:** the 11 Rego tests pass; OPA reads a `model.yaml` rendered by the module directly (taken from the `ios-xe-netascode` reference repo, which predates its VTY lines); with `merge_yaml.py` output standing in for the render, the report blocks the shipped RT1 to RT3 data with 15 violations (exit 1) and passes after the fix in Part 4 (exit 0); the HTML and JUnit files are generated and the JUnit parses.

**Not yet run:** the GitLab pipeline itself (including `access: developer`, `expose_as`, the JUnit upload, passing `model.yaml` between jobs and the `opa` runner image); `nac validate` (the targeted render), `nac plan`, `nac apply` and `nac test` from this repository; the Terraform module access from the runner; and the Rego against a fresh render of this repo's `data/`. Part 4's counts and its fix come from the `merge_yaml.py` stand-in, so confirm them on the first real run.

**Known limits:**

- The rules see the rendered model, including module defaults. Defaults could change which rules pass, which is why the first real run should confirm Part 4.
- Rendering runs a targeted `terraform apply` in the validate job, so it needs the state backend and module access, and it records the model file in Terraform state.
- Only four rules exist, and the NIST mappings are drafts.
- The data contains plaintext lab passwords. Do not copy it to production.
- The device state (running-config) check from the earlier guide is not in this version.
