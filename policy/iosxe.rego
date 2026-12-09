package nac.iosxe

import rego.v1

# Input: the merged Network as Code IOS-XE data model as JSON
# (scripts/merge_yaml.py data/ > merged-iosxe.json).
#
# Settings can sit at three levels: iosxe.global, iosxe.device_groups[] and iosxe.devices[].
# A device is checked against all three. Presence at any level counts.
# Rego knows only rule IDs; the control each rule supports lives in OSCAL.

# Rules implemented in this file. 
rules := {
	"iosxe_login_banner",
	"iosxe_vty_ssh_only",
	"iosxe_ntp_servers",
	"iosxe_logging_remote",
}

# Configuration blocks that apply to a device: global, its device groups, then its own.
effective_configs(device) := array.concat(array.concat(from_global, from_groups), own) if {
	from_global := [c | c := input.iosxe.global.configuration]
	from_groups := [g.configuration |
		some name in object.get(device, "device_groups", [])
		some g in input.iosxe.device_groups
		g.name == name
	]
	own := [c | c := device.configuration]
}

has_ntp(device) if {
	some cfg in effective_configs(device)
	count(cfg.ntp.servers) > 0
}

has_remote_logging(device) if {
	some cfg in effective_configs(device)
	count(cfg.logging.hosts) > 0
}

has_login_banner(device) if {
	some cfg in effective_configs(device)
	trim_space(cfg.banner.login) != ""
}

allows_telnet(vty) if vty.transport_input_all == true

allows_telnet(vty) if {
	some t in vty.transport_input
	lower(t) == "telnet"
}

violations contains v if {
	some device in input.iosxe.devices
	not has_ntp(device)
	v := {
		"rule": "iosxe_ntp_servers",
		"resource": device.name,
		"message": "No NTP server defined at global, device group or device level",
	}
}

violations contains v if {
	some device in input.iosxe.devices
	not has_remote_logging(device)
	v := {
		"rule": "iosxe_logging_remote",
		"resource": device.name,
		"message": "No remote syslog host defined at global, device group or device level",
	}
}

violations contains v if {
	some device in input.iosxe.devices
	not has_login_banner(device)
	v := {
		"rule": "iosxe_login_banner",
		"resource": device.name,
		"message": "No login banner defined at global, device group or device level",
	}
}

violations contains v if {
	some device in input.iosxe.devices
	some cfg in effective_configs(device)
	some vty in cfg.line.vtys
	allows_telnet(vty)
	v := {
		"rule": "iosxe_vty_ssh_only",
		"resource": device.name,
		"message": sprintf("VTY lines starting at %v allow Telnet", [object.get(vty, "number_from", "?")]),
	}
}

summary := {"rules": rules, "violations": violations}
