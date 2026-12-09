#!/usr/bin/env python3
"""Turn IOS-XE 'show running-config' text files into the same JSON shape as the NaC data model.

Usage: parse_running_config.py <dir-of-*.cfg>   (one file per device, device name = file name)

Because the output has the same shape as merged-iosxe.json, the SAME Rego rules check both what
you intend (YAML) and what is running (device). Everything is put in each device's own
configuration block. Supports: ntp server, logging host, banner login, line vty transport input.
Standard library only.
"""
import json
import pathlib
import re
import sys


def parse(text):
    cfg = {"ntp": {"servers": []}, "logging": {"hosts": []}, "banner": {"login": ""}, "line": {"vtys": []}}
    for m in re.finditer(r"^ntp server (?:vrf \S+ )?(\S+)", text, re.M):
        cfg["ntp"]["servers"].append({"ip": m.group(1)})
    for m in re.finditer(r"^logging host (\S+)", text, re.M):
        cfg["logging"]["hosts"].append({"ip": m.group(1)})
    m = re.search(r"^banner login (\^C|\S)(.*?)\1", text, re.M | re.S)
    if m:
        cfg["banner"]["login"] = m.group(2).strip()
    for m in re.finditer(r"^line vty (\d+) (\d+)\n((?:[ \t]+.*\n?)*)", text, re.M):
        vty = {"number_from": int(m.group(1)), "number_to": int(m.group(2)), "transport_input": []}
        t = re.search(r"transport input (.+)", m.group(3))
        if t:
            vty["transport_input"] = t.group(1).split()
        else:
            vty["transport_input"] = ["all"]  # IOS default is every protocol
        if "all" in vty["transport_input"]:
            vty["transport_input_all"] = True
        cfg["line"]["vtys"].append(vty)
    return cfg


def main(folder):
    devices = [
        {"name": p.stem, "configuration": parse(p.read_text())}
        for p in sorted(pathlib.Path(folder).glob("*.cfg"))
    ]
    json.dump({"iosxe": {"devices": devices}}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
