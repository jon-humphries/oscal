# Lab Guide: Compliance as Code for Cisco IOS-XE

OSCAL with two policy engines: OPA and Rego for Network as Code, Kyverno for Cisco Virtual Kubelet. Time: about 3 hours 50 minutes for both tracks. Level: beginner.

> Snapshot of the lab guide Claude Doc. If the two differ, the Doc is newer: https://claude.ai/artifact/8XHQxxhadcx8vG5cLo3CTn

## Overview

You will build a pipeline that blocks a bad Cisco IOS-XE change and names the NIST 800-53 control it breaks, using two policy engines on two use cases. Running everything takes about 3 hours 50 minutes; one track plus the shared parts takes about 2 hours 50 minutes.

| | Track A: OPA and Rego | Track B: Kyverno |
| --- | --- | --- |
| Use case | Check IOS-XE Network as Code YAML before it is deployed, and check a device's running-config | Check the Kubernetes resources that connect IOS-XE devices to a cluster through Cisco Virtual Kubelet |
| Input | `*.nac.yaml` files, `show running-config` text | `CiscoDevice` YAML |
| Policy | `policy/iosxe.rego` | `kyverno/policies/cvk-device-baseline.yaml` |
| OSCAL file | `component-definition-iosxe.json` | `component-definition-cvk.json` |
| NIST controls | AC-8, AC-17, AU-8, AU-12 | SC-8, SC-23, IA-5 |

Both tracks share one OSCAL layer and one report. Work in pairs if you like: one person per track, then compare in Part 11.

By the end you can:

- Explain what Network as Code, OSCAL, Rego and Kyverno each do
- Follow how a rule ID in a policy links to a NIST control in OSCAL
- Run both engines locally and read the per-control report
- Make a GitLab merge request fail on a non-compliant change, then fix it

| Part | Topic | Track | Minutes |
| --- | --- | --- | --- |
| 0 | Concepts | Shared | 10 |
| 1 | What is Network as Code | Shared | 20 |
| 2 | Set up | Shared | 15 |
| 3 | Read the OSCAL component definitions | Shared | 20 |
| 4 | Check IOS-XE YAML | A | 25 |
| 5 | Read a Rego rule and its tests | A | 25 |
| 6 | Check device state | A | 20 |
| 7 | Cisco Virtual Kubelet and Kyverno | B | 15 |
| 8 | Run Kyverno on CiscoDevice resources | B | 25 |
| 9 | Change a Kyverno policy | B | 20 |
| 10 | Run both in GitLab CI | Shared | 25 |
| 11 | Compare the two engines | Shared | 10 |
| Optional | Add your own Rego rule | A | 40 |

**You need:**

- A Cisco dCloud lab PC, reached from your own workstation, with Python 3.10 or later, PyYAML and git
- Track A: the OPA binary (version 1.x; the rules use `import rego.v1`)
- Track B: the Kyverno CLI (the repo's CI file names the version it expects)
- A GitLab project with a runner that can run Docker images
- Optional: a lab IOS-XE device for Part 6, and a Kubernetes cluster running Cisco Virtual Kubelet for the live Kyverno demo in Part 8. Neither is required; the Kyverno CLI reads files.

**Instructor setup.** Before the session, check on the dCloud lab PC that Python, PyYAML, git, OPA and the Kyverno CLI are installed, and that the PC can reach your GitLab project and GitHub (the pipeline downloads the Kyverno CLI from there). Dry-run the whole lab on the PC first.

**Status of the lab files.** The Python scripts were tested. The Rego rules, the Kyverno policy and CLI flags, the Trestle import and the pipeline have not been run end to end, so an instructor should do one dry run first. Expected outputs below are approximate.

## Part 0: Concepts (10 minutes)

Compliance as code means a requirement is written once as data and checked automatically on every change. Four pieces make that work:

1. **Control** (NIST 800-53): a written requirement, for example AC-17 remote access. OSCAL publishes the NIST catalog as machine-readable data.
2. **Component definition** (OSCAL): a file where a vendor says "this product supports control AC-17 through rule `iosxe_vty_ssh_only`". It is the claim.
3. **Rule** (Rego run by OPA, or Kyverno): code or policy that answers pass or fail for one rule ID against a config. It is the check.
4. **Report**: a script that joins results to controls, so a failure reads "AC-17 failed on SWITCH1" instead of "rule 14 failed".

How it lines up with OSCAL Compass, the CNCF project family: Trestle manages OSCAL files, and Compliance-to-Policy (C2P) turns component definitions into policy-engine checks and collects results. Kyverno is one of C2P's documented engines. In this lab `report.py` stands in for result normalisation, and OPA is used directly because it suits network data well.

The flow in this lab:

1. Validate the OSCAL files
2. Prepare the inputs (merge YAML, parse running-config)
3. Run the checks: Rego for Track A, Kyverno for Track B
4. Report per control and fail the pipeline on any failure

**Check yourself:** where does the link between a rule and a NIST control live? (Answer: in the OSCAL file, as a `rule-id` property. The policy files only know rule IDs.)

## Part 1: What is Network as Code (20 minutes)

Both tracks check the same kind of thing: network configuration kept as data. Read about it first.

**The short version.** Network as Code (NaC) is a methodology, not a product. It applies Infrastructure as Code ideas to networks: you describe the desired state in plain YAML files kept in git, and automation applies them. The components are open source; Cisco offers support through its services. For IOS-XE, the YAML lives in `*.nac.yaml` files that follow the familiar CLI structure. A Terraform module maps the data to IOS-XE resources, and the provider talks to the device over NETCONF (port 830 by default, which must be enabled on each device).

**Why compliance cares.** The configuration is reviewable data before it reaches a device, so a policy can check it in a merge request. That is the whole idea of this lab.

**Reading list (about 15 minutes).**

| Read | What to look for |
| --- | --- |
| [Network as Code home](https://netascode.cisco.com/) | The overall pitch and the list of supported architectures |
| [What is Network as Code?](https://netascode.cisco.com/docs/start/what_is_network_as_code) | The YAML-to-Terraform flow and the example data files |
| [Network as Code for IOS-XE: introduction](https://netascode.cisco.com/docs/start/iosxe/introduction/) | Data model, Terraform module, device groups and templates |
| [IOS-XE first steps](https://netascode.cisco.com/docs/start/iosxe/first_steps/) | A minimal working example |
| [Data models](https://netascode.cisco.com/docs/data_models) | The exact YAML keys the rules in this lab check |
| [FAQ](https://netascode.cisco.com/support/faq) | Is it a product, is it free, who supports it |
| [Cisco white paper: Automate Network Infrastructure using Network as Code](https://www.cisco.com/c/en/us/solutions/collateral/executive-perspectives/technology-perspectives/automate-network-infrastructure-code-wp.html) | Optional background for managers |

**Questions to answer after reading.**

1. Is Network as Code a product? Who supports it?
2. In what format is the desired state written, and where is it stored?
3. What does the IOS-XE Terraform provider use to talk to a device?
4. Why can a policy check the YAML before anything is deployed?
5. Settings can sit at global, device group and device level. Why does that matter for a check?

**Answers:** 1. No, it is a methodology built on open-source parts; Cisco services provide support. 2. YAML, in git. 3. NETCONF. 4. The YAML is plain data, so it can be read in a merge request. 5. A rule must look at all levels together, or it will report a setting as missing when it is inherited.

## Part 2: Set up (15 minutes)

Connect to your Cisco dCloud lab PC from your workstation, using the session details your instructor shares. Run every command in this lab on the lab PC, not on your own machine.

Your instructor gives you the `oscal-pipeline` folder. Put it in a GitLab project and clone it.

1. Check the tools:

```bash
python3 --version
opa version        # Track A
kyverno version    # Track B
git --version
```

2. Install PyYAML if it is missing:

```bash
pip install pyyaml
```

3. Look at the layout:

```bash
cd oscal-pipeline
find . -type f ! -path './extras/*' | sort
```

| Folder | What it holds |
| --- | --- |
| `oscal/` | Component definitions for IOS-XE (Track A) and Cisco Virtual Kubelet (Track B) |
| `policy/` | Rego rules and tests (Track A) |
| `kyverno/` | The Kyverno policy (Track B) |
| `scripts/` | `merge_yaml.py`, `parse_running_config.py`, `kyverno_to_summary.py`, `report.py` |
| `examples/` | Good and bad inputs: `iosxe/`, `iosxe/state/`, `cvk/` |
| `.gitlab-ci.yml` | The pipeline |
| `extras/` | Earlier Terraform and Meraki work, not used in this lab |

4. Track A only: run the Rego unit tests. This proves OPA works.

```bash
opa test policy/ -v
```

**Expected:** every test shows `PASS`, 11 in total.

**If it fails:** an error about `import rego.v1` means your OPA is too old. Install version 1.x.

## Part 3: Read the OSCAL component definitions (20 minutes)

There are two, one per track. Open `oscal/component-definition-iosxe.json` first. Use an editor with JSON folding.

1. Find `components`. It holds one component, the IOS-XE device.
2. Find `control-implementations`. The `source` URL points at the NIST SP 800-53 rev5 catalog, which is how the file says which control set it uses.
3. Find `implemented-requirements`. Each entry has a `control-id` and a `props` list. Here is the first one, shortened:

```json
{
  "control-id": "ac-8",
  "description": "A system use notification (login banner) is shown before access is granted.",
  "props": [
    { "name": "rule-id", "value": "iosxe_login_banner" }
  ]
}
```

The property `rule-id` is the glue. The Rego file has a rule called `iosxe_login_banner`, and this entry says it supports control AC-8.

Now open `oscal/component-definition-cvk.json`. It has the same shape, but its rule IDs are Kyverno rule names, and the component is Cisco Virtual Kubelet's `CiscoDevice` resource instead of the switch itself.

**Exercise:** fill in both tables from the files.

| Control | IOS-XE rule ID (Track A) |
| --- | --- |
| ac-8 | `iosxe_login_banner` |
| ac-17 | |
| au-8 | |
| au-12 | |

| Control | CiscoDevice rule ID (Track B) |
| --- | --- |
| sc-8 | |
| sc-23 | |
| ia-5 | |

**Answers:** Track A: `iosxe_vty_ssh_only`, `iosxe_ntp_servers`, `iosxe_logging_remote`. Track B: `cvk-tls-enabled`, `cvk-tls-verify`, `cvk-credentials-secret`.

**Two things to know.** The mappings are drafts for your compliance team to confirm. The `rule-id` property uses a custom namespace; Trestle and C2P use their own property names, so aligning to them is a next step (see the last section).

## Track A, Part 4: Check IOS-XE YAML (25 minutes)

NaC describes IOS-XE devices as YAML under `iosxe.global`, `iosxe.device_groups[]` and `iosxe.devices[]`. The more specific level wins, and a setting at any level counts as present.

1. Look at the bad example, `examples/iosxe/bad/inventory.nac.yaml`. It has one switch whose VTY lines allow `ssh` and `telnet`, and nothing else.
2. Merge the YAML into one JSON document. OPA reads JSON:

```bash
python3 scripts/merge_yaml.py examples/iosxe/bad > merged-iosxe.json
```

3. Run the rules:

```bash
opa eval --format json -i merged-iosxe.json -d policy/iosxe.rego \
  "data.nac.iosxe.summary" > intent-iosxe.json
```

4. Turn the result into a control report:

```bash
python3 scripts/report.py intent-iosxe.json oscal/component-definition-iosxe.json
```

**Expected:** all four rules show `FAIL`. SWITCH1 has no banner, no NTP server, no remote syslog and allows Telnet. The report lists each violation under its control, and the command exits with code 1.

5. Repeat with the good folder, `examples/iosxe/good`. That folder has a `global.nac.yaml` file with NTP, syslog and a banner, and a device group that sets SSH only.

**Expected:** all four rules show `pass`, and the exit code is 0.

**Discuss:** in the good example, the switch itself sets almost nothing. Why does it still pass? (The rules look at global, group and device settings together.)

**Limit to know:** the merge script does not resolve NaC templates or variables. If your real data uses them, the check sees the unresolved text.

## Track A, Part 5: Read a Rego rule and its tests (25 minutes)

Open `policy/iosxe.rego`. Rego does not run top to bottom like Python. A rule says "this is true when all of these lines are true".

1. Read this helper. It is true when any applicable config block lists at least one NTP server:

```rego
has_ntp(device) if {
	some cfg in effective_configs(device)
	count(cfg.ntp.servers) > 0
}
```

2. Read the matching violation. It produces one violation for every device where `has_ntp` is not true:

```rego
violations contains v if {
	some device in input.iosxe.devices
	not has_ntp(device)
	v := {
		"rule": "iosxe_ntp_servers",
		"resource": device.name,
		"message": "No NTP server defined at global, device group or device level",
	}
}
```

3. Find `effective_configs`. It gathers the global block, the device's groups and the device's own block into one list. This is how inheritance works in the checks.
4. Find `rules` near the top and `summary` at the bottom. `report.py` reads these two, so the rule list in Rego must match the OSCAL file.

**Exercise A: break it on purpose.**

1. In `allows_telnet`, change `"telnet"` to `"telnetx"`.
2. Run `opa test policy/ -v`.
3. Read which test fails and why. A test that catches a broken rule is the point of the tests.
4. Undo the change.

**Exercise B: add a test.** Append this to `policy/iosxe_test.rego` and run the tests. It checks that `SSH` in capitals still passes:

```rego
test_uppercase_ssh_passes if {
	inp := {"iosxe": {"devices": [{"name": "SW1", "configuration": {
		"ntp": {"servers": [{"ip": "10.0.0.1"}]},
		"logging": {"hosts": [{"ip": "10.0.0.2"}]},
		"banner": {"login": "Authorised use only"},
		"line": {"vtys": [{"number_from": 0, "number_to": 15, "transport_input": ["SSH"]}]},
	}}]}}
	count(hit(inp)) == 0
}
```

**Expected:** 12 passing tests.

## Track A, Part 6: Check device state (20 minutes)

YAML shows what you intend. The device shows what is real. Here you check the device with the same Rego rules.

`scripts/parse_running_config.py` reads `show running-config` text and writes JSON in the same shape as the merged YAML. It understands four statements: `ntp server`, `logging host`, `banner login` and `line vty` with `transport input`.

1. Look at `examples/iosxe/state/bad/SWITCH1.cfg`. It sets no NTP, logging or banner, and VTY lines allow `telnet ssh`.
2. Parse, check and report:

```bash
python3 scripts/parse_running_config.py examples/iosxe/state/bad > state-iosxe.json
opa eval --format json -i state-iosxe.json -d policy/iosxe.rego \
  "data.nac.iosxe.summary" > state-result.json
python3 scripts/report.py state-result.json oscal/component-definition-iosxe.json
```

**Expected:** all four IOS-XE rules fail.

3. Repeat with `examples/iosxe/state/good`. **Expected:** all four pass.
4. **Optional, with a lab device.** Save the real config as `<device-name>.cfg` in a new folder, then parse that folder:

```bash
mkdir -p mystate
ssh admin@<device-ip> "show running-config" > mystate/<device-name>.cfg
python3 scripts/parse_running_config.py mystate > state-iosxe.json
```

Run steps 2 onward on `state-iosxe.json`. If your device uses statements the parser does not know, the rule will report them as missing; note which ones for the discussion below.

**Discuss:** can YAML pass while the device fails? Name two ways it happens. (Someone changed the device by hand; the change was never deployed.) What does that tell you about checking only one of the two?

## Track B, Part 7: Cisco Virtual Kubelet and Kyverno (15 minutes)

Track B uses the same IOS-XE hardware, reached through Kubernetes.

**Cisco Virtual Kubelet (CVK).** A kubelet is the agent that runs containers on a Kubernetes node. Virtual Kubelet is an open-source project that lets something that is not a normal node appear as one. [Cisco Virtual Kubelet](https://github.com/cisco-open/cisco-virtual-kubelet) is a provider that lets Kubernetes schedule container workloads on Catalyst switches and other IOS-XE devices that support app hosting. It talks to IOS-XE over RESTCONF, creates a virtual node for each device, and runs pods that the scheduler places on that node through the device's app hosting. Read the [project site](https://cisco-open.github.io/cisco-virtual-kubelet/) and the [Virtual Kubelet project](https://github.com/virtual-kubelet/virtual-kubelet).

**The resource you will check.** You tell CVK about a device with a `CiscoDevice` resource (`apiVersion: cisco.vk/v1alpha1`). This example is from the project's README, shortened:

```yaml
apiVersion: cisco.vk/v1alpha1
kind: CiscoDevice
metadata:
  name: cat9000-1
spec:
  driver: XE
  address: "192.168.1.100"
  username: admin
  credentialSecretRef:
    name: cat9000-1-creds
  tls:
    enabled: true
    insecureSkipVerify: true    # lab only
```

This resource decides how the cluster connects to the switch: whether TLS is used, whether the certificate is verified, and where the password comes from. The README's own example skips certificate verification and marks it "lab only". A policy is how you keep that from reaching production.

**Kyverno.** [Kyverno](https://kyverno.io/) is a policy engine for Kubernetes. Policies are YAML, so there is no new language to learn. In a live cluster a policy set to `Enforce` rejects a bad resource at admission. The Kyverno CLI can also run a policy against files, with no cluster, which is how this lab and the pipeline run it.

**Read the policy.** Open `kyverno/policies/cvk-device-baseline.yaml`. Each rule has the same parts:

1. `name`: the rule ID that the OSCAL file refers to
2. `match`: which resources it applies to (here, `CiscoDevice`)
3. `validate`: the test, written as either a `pattern` that the resource must match, or a `deny` with conditions that block it
4. `message`: what the engineer sees on failure

| Rule | Fails when | Control |
| --- | --- | --- |
| `cvk-tls-enabled` | `spec.tls.enabled` is not true | SC-8 |
| `cvk-tls-verify` | `spec.tls.insecureSkipVerify` is true | SC-23 |
| `cvk-credentials-secret` | `spec.credentialSecretRef.name` is missing | IA-5 |

**Check yourself:** which two rules use `deny` and which uses `pattern`? (The two TLS rules use `deny`; the credentials rule uses `pattern`.)

## Track B, Part 8: Run Kyverno on CiscoDevice resources (25 minutes)

1. Look at `examples/cvk/bad/devices.yaml`. It holds two devices. `cat9000-1` skips certificate verification and has no credentials Secret. `cat9000-2` has TLS turned off.
2. Run the policy on the file:

```bash
kyverno apply kyverno/policies/cvk-device-baseline.yaml \
  --resource examples/cvk/bad/devices.yaml \
  --policy-report --output-format json > kyverno-report.json
```

3. Convert the Kyverno report into the summary the report script reads, then report:

```bash
python3 scripts/kyverno_to_summary.py kyverno/policies/cvk-device-baseline.yaml kyverno-report.json > intent-cvk.json
python3 scripts/report.py intent-cvk.json oscal/component-definition-cvk.json
```

**Expected:** all three rules fail. `cvk-tls-verify` and `cvk-credentials-secret` fail on `cat9000-1`; `cvk-tls-enabled` fails on `cat9000-2`. The command exits with code 1.

4. Repeat with `examples/cvk/good`. **Expected:** all three pass, exit code 0.

**If the report looks empty or the converter errors:** open `kyverno-report.json`. Kyverno versions print the report slightly differently, and the converter may need a small change. It was tested only against a hand-written sample of the format.

**Live cluster demo (optional, for the presenter).** With CVK installed, apply the policy and then the bad resource:

```bash
kubectl apply -f kyverno/policies/cvk-device-baseline.yaml
kubectl apply -f examples/cvk/bad/devices.yaml
```

The expectation is that Kyverno rejects the resource with the rule's message. This has not been run here.

**Discuss:** the same check ran on files and would run at admission in a cluster. What does the pipeline catch that admission does not, and the reverse? (The pipeline catches it in the merge request, earlier; admission also stops someone who applies directly to the cluster.)

## Track B, Part 9: Change a Kyverno policy (20 minutes)

You will add a rule that forbids the default `admin` username, then wire it to OSCAL.

1. Add this rule to the end of `rules:` in `kyverno/policies/cvk-device-baseline.yaml`:

```yaml
    - name: cvk-no-default-admin
      match:
        any:
          - resources:
              kinds:
                - CiscoDevice
      validate:
        message: "spec.username must not be the default admin account."
        deny:
          conditions:
            any:
              - key: "{{ request.object.spec.username || '' }}"
                operator: Equals
                value: admin
```

2. Run Part 8 steps 2 and 3 on `examples/cvk/good`.

**Expected:** the report prints a mapping problem: Kyverno has a rule that OSCAL does not name. Exit code 1. The same check exists on the Rego side.

3. Choose a control for it. Look in the NIST SP 800-53 rev5 catalog; AC-2 (account management) and IA-5 (authenticator management) are reasonable candidates. This choice is a compliance decision, so write down why you chose it.
4. Add a requirement to the `implemented-requirements` list in `oscal/component-definition-cvk.json`. Generate a new UUID with `python3 -c "import uuid; print(uuid.uuid4())"`:

```json
{
  "uuid": "<your new uuid>",
  "control-id": "ac-2",
  "description": "The default admin account is not used to onboard devices.",
  "props": [
    { "name": "rule-id", "ns": "https://example.com/ns/oscal/pipeline", "value": "cvk-no-default-admin" }
  ]
}
```

5. Run the report again.

**Expected:** the mapping problem is gone, and `cvk-no-default-admin` shows `FAIL` for `cat9000-1`, because the good example uses `admin`.

6. Change `username` in `examples/cvk/good/cat9000-1.yaml` to another value and run again. **Expected:** all four rules pass.

## Part 10: Run both in GitLab CI (25 minutes)

The pipeline in `.gitlab-ci.yml` has five jobs:

| Job | Stage | What it does |
| --- | --- | --- |
| `oscal-validate` | validate | Installs Trestle and imports each OSCAL file, which checks its schema |
| `prepare` | prepare | Merges the NaC YAML and parses the running-config into JSON |
| `rego` | check | Track A: runs the unit tests, then the rules on intent and on state |
| `kyverno-cvk` | check | Track B: downloads the Kyverno CLI and runs the policy on the CiscoDevice files |
| `control-report` | report | Prints a pass or fail per control and fails on any failure |

The jobs read these variables at the top of the file: `IOSXE_DATA`, `IOSXE_STATE`, `CVK_DATA` and `KYVERNO_VERSION`. The first three default to the good examples.

1. Push the repo to your GitLab project on the `main` branch. Open **Build > Pipelines** and wait for the run.

**Expected:** all jobs pass. Open the `control-report` log and read the three tables.

2. Create a branch called `bad-change`. In `.gitlab-ci.yml`, point two variables at the bad folders:

```yaml
IOSXE_DATA: examples/iosxe/bad
CVK_DATA: examples/cvk/bad
```

3. Commit, push and open a merge request.

**Expected:** `rego` and `kyverno-cvk` pass, because finding violations is not a tool error. `control-report` fails, and its log lists AC-8, AC-17, AU-8 and AU-12 for SWITCH1, and SC-8, SC-23 and IA-5 for the CiscoDevice resources.

4. Fix the merge request by setting both variables back to `good`. Push.

**Expected:** the pipeline goes green and the merge request can merge.

5. Point the variables at your own NaC folder, saved running-configs and `CiscoDevice` files, and run again.

**Tips:** pin the OPA image to a version tag instead of `latest-debug`. The OPA image has no Python, which is why `prepare` and `rego` are separate jobs. The `kyverno-cvk` job downloads the CLI from the Kyverno releases page; confirm the asset name for your version there. In a real project the bad data would arrive in the merge request's own files; changing a variable is a demo shortcut.

## Part 11: Compare the two engines (10 minutes)

Both tracks ended in the same report, with different engines underneath. That is the point of the OSCAL layer: the controls and the report do not change when the engine does.

| | OPA and Rego | Kyverno |
| --- | --- | --- |
| Used here for | IOS-XE NaC YAML and running-config | `CiscoDevice` Kubernetes resources |
| Policy form | A small language (Rego) | YAML with patterns and conditions |
| Built for | General-purpose policy over any JSON data | Kubernetes first |
| Where it runs | CLI in CI, or as a service | CLI in CI, or in the cluster at admission |
| Learning curve | Higher, then very flexible | Lower for anyone who knows Kubernetes YAML |

Kyverno was built for Kubernetes, but its [kyverno-json](https://kyverno.github.io/kyverno-json/) project applies Kyverno policies to any JSON or YAML payload, including Terraform plans. So a Kyverno-only team could also check the NaC YAML. Which engine to choose is a team decision about skills and where checks should run.

**Discuss:**

1. Which engine fit your use case better, and why?
2. Which changes did you make in the policy, and which in OSCAL? Who should own each in a real team?
3. What would have to change to add a third engine? (A new policy folder, a converter to the summary shape, and a new component definition.)

**Optional.** The next section is a worked example of the same IOS-XE checks in kyverno-json.

## Worked example: the IOS-XE checks in kyverno-json (30 minutes, optional)

This runs the four Track A rules with Kyverno instead of Rego, against the same NaC YAML and the same OSCAL file. It is for people who want to test whether a Kyverno-only team could cover network YAML. Follow the [kyverno-json quick start](https://kyverno.github.io/kyverno-json/latest/quick-start/) alongside it.

**Why one extra step.** The Rego rules walk global, device group and device settings themselves. A kyverno-json policy is a set of assertions on one document, so `scripts/flatten_iosxe.py` first writes one file per device with its effective settings:

```json
{
  "name": "SWITCH1",
  "ntp_servers": [],
  "logging_hosts": [],
  "banner": "",
  "vtys": [{ "number_from": 0, "transport_input": ["ssh", "telnet"], "transport_input_all": false }]
}
```

**Read the policy.** Open `kyverno-json/policies/iosxe-baseline.yaml`. The rule names are the same IDs as in the Rego file, so `component-definition-iosxe.json` works unchanged. The Telnet rule shows the two ideas to learn:

```yaml
- name: iosxe_vty_ssh_only
  assert:
    all:
      - message: A VTY line allows Telnet
        check:
          ~.vtys:
            (contains(transport_input, 'telnet')): false
            (transport_input_all): false
```

1. `~.vtys` means check every element of the `vtys` list.
2. A key in brackets, such as `(contains(transport_input, 'telnet'))`, is an expression evaluated on that element. Its value is the result the check expects.

**Run it.**

```bash
python3 scripts/merge_yaml.py examples/iosxe/bad > merged-iosxe.json
python3 scripts/flatten_iosxe.py merged-iosxe.json flat/
python3 scripts/kyverno_json_check.py kyverno-json/policies/iosxe-baseline.yaml flat/ > intent-iosxe-kyverno.json
python3 scripts/report.py intent-iosxe-kyverno.json oscal/component-definition-iosxe.json
```

**Expected:** all four rules fail on SWITCH1, the same as the Rego result in Part 4. Repeat with `examples/iosxe/good` for all passes.

The checker runs `kyverno json scan` from the Kyverno CLI, which is experimental and needs `KYVERNO_EXPERIMENTAL=true`; the script sets it. To use the standalone tool, set `KYVERNO_JSON_CMD="kyverno-json scan"`.

**What to verify, since this has not been run.**

- The policy follows the quick start's syntax, but I have not confirmed that an expression key such as ``(length(ntp_servers) > `0`)`` works at the top of a `check`.
- The checker reads the text output (`- policy / rule / FAILED: message`) shown in the quick start. If your version prints something different, adjust the pattern in `scripts/kyverno_json_check.py`.

**Compare with Rego.**

| | Rego (`policy/iosxe.rego`) | kyverno-json (`iosxe-baseline.yaml`) |
| --- | --- | --- |
| Inheritance across global, group, device | In the rule, a helper walks all levels | Before the policy, in `flatten_iosxe.py` |
| Rule logic | Code | Assertions in YAML |
| Unit tests | `opa test` with test files | Not set up in this lab |
| Maturity for this input | Built for general data | Generic JSON mode is newer |

**Discuss:** which was quicker to read? Where did the logic end up, and who would maintain it?

## Optional challenge, Track A: add your own Rego rule (40 minutes)

You will add a rule that requires at least two different NTP servers, then wire it to OSCAL. This shows the whole chain and why the report checks that Rego and OSCAL agree.

1. In `policy/iosxe.rego`, add the rule ID to the `rules` set:

```rego
"iosxe_ntp_redundant",
```

2. Add the check and its violation (anywhere above `summary`):

```rego
ntp_ips(device) := {s.ip |
	some cfg in effective_configs(device)
	some s in cfg.ntp.servers
}

violations contains v if {
	some device in input.iosxe.devices
	count(ntp_ips(device)) < 2
	v := {
		"rule": "iosxe_ntp_redundant",
		"resource": device.name,
		"message": "Fewer than two distinct NTP servers",
	}
}
```

3. Run the Part 4 commands on `examples/iosxe/good`.

**Expected:** the report prints a mapping problem: Rego has a rule that OSCAL does not name. Exit code 1. This is the check that stops a rule from running with no control behind it.

4. In `oscal/component-definition-iosxe.json`, add a second property to the `au-8` requirement:

```json
{ "name": "rule-id", "ns": "https://example.com/ns/oscal/pipeline", "value": "iosxe_ntp_redundant" }
```

5. Run the report again.

**Expected:** the mapping problem is gone, and `iosxe_ntp_redundant` now shows `FAIL` for SWITCH1, because the good example defines only one NTP server.

6. Fix the data: add a second server under `ntp.servers` in `examples/iosxe/good/global.nac.yaml`, then run the report again.

**Expected:** all five rules pass.

7. Write a test for the new rule in `policy/iosxe_test.rego`, one passing input and one failing, and run `opa test policy/ -v`.

**Discuss:** why does `ntp_ips` collect IP addresses into a set? (If the same server is listed at global and device level, it counts once.) Is two servers the right policy for your organisation? A rule is only as good as the requirement behind it; confirm it with your compliance team.

## Troubleshooting, links and next steps

| Symptom | Likely cause and fix |
| --- | --- |
| `opa: command not found` | OPA is not installed or not on your PATH |
| Error about `import rego.v1` | OPA is older than 1.x; upgrade |
| `report.py` fails with a `result` key error | OPA returned nothing. Check the `-d` file and the query name (`data.nac.iosxe.summary`) |
| Report says "Mapping problems" | A rule ID differs between the policy and OSCAL. Fix the spelling or add the missing property |
| Everything passes but you expected a failure | The variable or folder still points at `good` |
| Merge output is empty | The folder has no `*.yaml` files |
| `kyverno_to_summary.py` finds no violations on bad data | Open `kyverno-report.json`; the report layout may differ in your Kyverno version |
| `kyverno-cvk` cannot download the CLI | The asset name or version is wrong, or the runner has no access to GitHub |
| `oscal-validate` fails in CI | Read the Trestle error. The runner needs network access to install `compliance-trestle`; the job has not been run end to end |
| Runner cannot pull an image | Check the runner's registry access, or mirror the image |

**How this lab lines up with OSCAL Compass**

| OSCAL Compass idea | In this lab |
| --- | --- |
| Catalog (NIST 800-53 rev5) | Referenced by URL in each component definition |
| Component definition | `oscal/component-definition-*.json` (vendor claim) |
| Policy engine | OPA and Rego (Track A), Kyverno (Track B) |
| Results | Text report from `report.py` |

Learn more at [OSCAL Compass](https://oscal-compass.dev/).

**Links used in this lab**

- [Network as Code](https://netascode.cisco.com/) and its [IOS-XE introduction](https://netascode.cisco.com/docs/start/iosxe/introduction/)
- [Cisco Virtual Kubelet](https://github.com/cisco-open/cisco-virtual-kubelet)
- [Kyverno](https://kyverno.io/) and [kyverno-json](https://kyverno.github.io/kyverno-json/)
- [Open Policy Agent](https://www.openpolicyagent.org/)

**Next steps**

- Use the property names Trestle and C2P expect, and split the vendor claim from the validation checks, as in the OSCAL Compass end-to-end demo. Check the exact names in the Trestle docs first.
- Emit OSCAL Assessment Results instead of a text report.
- Collect running-config automatically from lab devices.
- Check the CVK `Pod` resources that run on the device, not only the `CiscoDevice` resource. This needs the pod and node-selector conventions from the CVK docs, which this lab does not confirm.
- Add a profile that selects the controls your customer cares about.
