# Compliance as code for Cisco IOS-XE: OSCAL, OPA/Rego and Kyverno

One OSCAL layer, two policy engines, two use cases. The full lab guide is in [`docs/lab-guide.md`](docs/lab-guide.md).

| | Track A: OPA/Rego | Track B: Kyverno |
|---|---|---|
| Use case | Check IOS-XE Network as Code (NaC) YAML before deploy, and a device's running-config | Check the Kubernetes resources that onboard IOS-XE devices through Cisco Virtual Kubelet |
| Input | `*.nac.yaml`, `show running-config` | `CiscoDevice` YAML (`cisco.vk/v1alpha1`) |
| Policy | `policy/iosxe.rego` | `kyverno/policies/cvk-device-baseline.yaml` |
| OSCAL | `oscal/component-definition-iosxe.json` | `oscal/component-definition-cvk.json` |
| Controls | ac-8, ac-17, au-8, au-12 | sc-8, sc-23, ia-5 |

All mappings are drafts. Have your compliance team confirm them.

## OSCAL Compass alignment

| OSCAL Compass idea | In this lab | Owner |
|---|---|---|
| Catalog (NIST 800-53 rev5) | Referenced by URL in each component definition | Regulator / NIST |
| Component definition | The two files in `oscal/` | Vendor |
| Policy engine | OPA (Track A), Kyverno (Track B) | Engineering |
| Results | Per-control text report from `scripts/report.py` | Pipeline |

Not in the lab yet: a profile, Trestle markdown authoring, OSCAL Assessment Results output.

## Layout

```
oscal/      component definitions
policy/     Rego rules and tests (Track A)
kyverno/    Kyverno policy (Track B)
scripts/    merge_yaml.py, parse_running_config.py, kyverno_to_summary.py, report.py
examples/   good and bad inputs: iosxe/, iosxe/state/, cvk/
extras/     earlier Terraform and Meraki work, not used in the lab
```

## Run it locally

Needs Python 3 with PyYAML, `opa`, and for Track B the `kyverno` CLI.

```bash
# Track A
opa test policy/ -v
python3 scripts/merge_yaml.py examples/iosxe/bad > merged-iosxe.json
opa eval --format json -i merged-iosxe.json -d policy/iosxe.rego "data.nac.iosxe.summary" > intent-iosxe.json
python3 scripts/report.py intent-iosxe.json oscal/component-definition-iosxe.json

# Track B
kyverno apply kyverno/policies/cvk-device-baseline.yaml --resource examples/cvk/bad/devices.yaml \
  --policy-report --output-format json > kyverno-report.json
python3 scripts/kyverno_to_summary.py kyverno/policies/cvk-device-baseline.yaml kyverno-report.json > intent-cvk.json
python3 scripts/report.py intent-cvk.json oscal/component-definition-cvk.json
```

Swap `bad` for `good` to see a pass.

## Worked example: the IOS-XE checks in kyverno-json (optional)

The same four IOS-XE rules, written for Kyverno instead of Rego, reusing the same OSCAL file.
kyverno-json checks plain assertions, so one extra step flattens each device's global, group and device settings first.

```bash
python3 scripts/merge_yaml.py examples/iosxe/bad > merged-iosxe.json
python3 scripts/flatten_iosxe.py merged-iosxe.json flat/
python3 scripts/kyverno_json_check.py kyverno-json/policies/iosxe-baseline.yaml flat/ > intent-iosxe-kyverno.json
python3 scripts/report.py intent-iosxe-kyverno.json oscal/component-definition-iosxe.json
```

It runs `kyverno json scan` from the Kyverno CLI, which is experimental. Set `KYVERNO_JSON_CMD="kyverno-json scan"` to use the standalone tool instead. Expected on `bad`: all four rules fail on SWITCH1, the same as the Rego result.
The policy syntax follows the kyverno-json quick start. It has not been run, so check the first run closely.

## Status

The Python scripts were tested locally. The Rego, the Kyverno policy and CLI flags, the Trestle import and the pipeline have not been run end to end, so expect small fixes on first run. The Kyverno report parser was tested only against a hand-written sample of the report format.
