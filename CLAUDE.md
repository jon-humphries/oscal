# CLAUDE.md

Context for continuing this project from any machine.

## What this is

A beginner lab (about 3h50 for both tracks) that shows compliance as code for Cisco IOS-XE, aligned with the OSCAL Compass / CNCF approach. It will be demoed to industry customers, so keep it simple, consistent and honest about what is verified.

One OSCAL layer, two policy engines, two use cases:

- **Track A (OPA/Rego):** IOS-XE Network as Code (`*.nac.yaml`) YAML before deploy, and `show running-config` state. Controls AC-8, AC-17, AU-8, AU-12.
- **Track B (Kyverno):** Cisco Virtual Kubelet `CiscoDevice` resources (`cisco.vk/v1alpha1`). Controls SC-8, SC-23, IA-5. A colleague demos this track.
- **Optional:** the Track A checks rewritten for kyverno-json (`kyverno-json/`).

Flow: validate OSCAL (Trestle) -> prepare inputs -> run checks -> `scripts/report.py` joins results to NIST controls and fails on any failure.

## Layout

```
oscal/        component definitions (rule-id props link policy rules to NIST controls)
policy/       Rego rules and tests (Track A)
kyverno/      Kyverno ClusterPolicy (Track B)
kyverno-json/ kyverno-json policy (optional worked example)
scripts/      merge_yaml.py, parse_running_config.py, flatten_iosxe.py,
              kyverno_to_summary.py, kyverno_json_check.py, report.py
examples/     good and bad inputs: iosxe/, iosxe/state/, cvk/
extras/       earlier Terraform and Meraki work, not used. Meraki was dropped on purpose.
.gitlab-ci.yml  jobs: oscal-validate, prepare, rego, kyverno-cvk, control-report
```

## How the glue works

Policies know only rule IDs (Rego rule names, Kyverno rule names). Each OSCAL `implemented-requirement` has a `rule-id` prop, and `report.py` joins them. It reports a mapping problem if a policy rule has no OSCAL entry, or the reverse. This custom prop (`https://example.com/ns/oscal/pipeline`) is not the namespace Trestle/C2P read; aligning to it is a known next step.

## Commands

```bash
opa test policy/ -v                       # 11 tests (12 after the lab exercise)
python3 scripts/merge_yaml.py examples/iosxe/bad > merged-iosxe.json
opa eval --format json -i merged-iosxe.json -d policy/iosxe.rego "data.nac.iosxe.summary" > intent-iosxe.json
python3 scripts/report.py intent-iosxe.json oscal/component-definition-iosxe.json
```

See `README.md` for Track B and the kyverno-json example.

## Status: not yet run end to end

Tested locally: the Python scripts, on sample inputs. **Not run:** the Rego and its tests, the Kyverno policy and CLI flags, kyverno-json syntax, the Trestle import, the GitLab pipeline. The first real run will likely need small fixes. Known weak points:

- `kyverno_to_summary.py` is tested only against a hand-written sample of Kyverno's `--policy-report --output-format json` output.
- `kyverno_json_check.py` parses text output from the kyverno-json quick start; the expression keys in `iosxe-baseline.yaml` are unconfirmed at the top level of a `check`.
- The Kyverno CLI download URL and asset name in `.gitlab-ci.yml` are a guess (`KYVERNO_VERSION`).
- `merge_yaml.py` does not resolve NaC templates or variables.
- `parse_running_config.py` handles only: `ntp server`, `logging host`, `banner login`, `line vty` + `transport input`.
- All NIST control mappings are drafts for a compliance team to confirm.

## Decisions to keep

- Use only Network as Code keys confirmed in the docs at netascode.cisco.com. Do not add unconfirmed rules to the live path.
- OPA is used directly; no first-party OSCAL Compass OPA plugin was found. C2P documents Kyverno, OCM and Auditree.
- Do not claim anything works until it has been run. Say plainly what is unverified.
- The lab runs on a Cisco dCloud lab PC that learners connect to from their workstations.

## Related

- The lab guide is in `docs/lab-guide.md` (a snapshot). The editable source is a Claude Doc: https://claude.ai/artifact/8XHQxxhadcx8vG5cLo3CTn
- A slide deck for executives exists as a separate artifact; it predates the two-engine story and has not been updated.

## Next steps

1. Dry-run everything on the dCloud lab PC and fix what breaks.
2. Mirror the repo to a GitLab project and run the pipeline.
3. Use Trestle/C2P property names; split vendor claim and validation checks.
4. Emit OSCAL Assessment Results instead of a text report.
5. Automate running-config collection; add pod-level Kyverno checks once the CVK pod conventions are confirmed.
