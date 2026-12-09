#!/usr/bin/env python3
"""Flatten merged IOS-XE NaC JSON into one file per device with the effective settings.

Usage: flatten_iosxe.py <merged-iosxe.json> <output-dir>

The Rego rules walk global, device group and device levels themselves. kyverno-json policies
are simple assertions, so this step does that walk first. Standard library only.
"""
import json
import pathlib
import sys


def effective(device, iosxe):
    blocks = []
    if "configuration" in iosxe.get("global", {}):
        blocks.append(iosxe["global"]["configuration"])
    for name in device.get("device_groups", []):
        for g in iosxe.get("device_groups", []):
            if g.get("name") == name and "configuration" in g:
                blocks.append(g["configuration"])
    if "configuration" in device:
        blocks.append(device["configuration"])

    out = {"name": device["name"], "ntp_servers": [], "logging_hosts": [], "banner": "", "vtys": []}
    for cfg in blocks:
        out["ntp_servers"] += [s.get("ip") for s in cfg.get("ntp", {}).get("servers", [])]
        out["logging_hosts"] += [h.get("ip") for h in cfg.get("logging", {}).get("hosts", [])]
        banner = cfg.get("banner", {}).get("login", "").strip()
        if banner:
            out["banner"] = banner  # the most specific level wins
        for vty in cfg.get("line", {}).get("vtys", []):
            out["vtys"].append(
                {
                    "number_from": vty.get("number_from"),
                    "transport_input": [str(t).lower() for t in vty.get("transport_input", [])],
                    "transport_input_all": vty.get("transport_input_all") is True,
                }
            )
    return out


def main(merged_path, out_dir):
    iosxe = json.load(open(merged_path)).get("iosxe", {})
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for device in iosxe.get("devices", []):
        flat = effective(device, iosxe)
        (out / f"{flat['name']}.json").write_text(json.dumps(flat, indent=2) + "\n")
        print(f"wrote {out / (flat['name'] + '.json')}", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
