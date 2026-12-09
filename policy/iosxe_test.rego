package nac.iosxe_test

import rego.v1

import data.nac.iosxe

hit(inp) := {v.rule | some v in iosxe.violations with input as inp}

compliant := {"iosxe": {
	"global": {"configuration": {
		"ntp": {"servers": [{"ip": "10.0.0.1"}]},
		"logging": {"hosts": [{"ip": "10.0.0.2"}]},
		"banner": {"login": "Authorised use only"},
	}},
	"devices": [{"name": "SW1", "configuration": {"line": {"vtys": [{
		"number_from": 0,
		"number_to": 15,
		"transport_input": ["ssh"],
	}]}}}],
}}

bare := {"iosxe": {"devices": [{"name": "SW1"}]}}

telnet_listed := {"iosxe": {"devices": [{"name": "SW1", "configuration": {"line": {"vtys": [{
	"number_from": 0,
	"transport_input": ["ssh", "telnet"],
}]}}}]}}

telnet_all := {"iosxe": {"devices": [{"name": "SW1", "configuration": {"line": {"vtys": [{
	"number_from": 0,
	"transport_input_all": true,
}]}}}]}}

telnet_in_group := {"iosxe": {
	"device_groups": [{"name": "G1", "configuration": {"line": {"vtys": [{
		"number_from": 0,
		"transport_input": ["telnet"],
	}]}}}],
	"devices": [{"name": "SW1", "device_groups": ["G1"]}],
}}

global_ntp_only := {"iosxe": {
	"global": {"configuration": {"ntp": {"servers": [{"ip": "10.0.0.1"}]}}},
	"devices": [{"name": "SW1"}],
}}

test_compliant_device_has_no_violations if count(hit(compliant)) == 0

test_bare_device_missing_ntp if "iosxe_ntp_servers" in hit(bare)

test_bare_device_missing_logging if "iosxe_logging_remote" in hit(bare)

test_bare_device_missing_banner if "iosxe_login_banner" in hit(bare)

test_telnet_in_list_is_flagged if "iosxe_vty_ssh_only" in hit(telnet_listed)

test_transport_all_is_flagged if "iosxe_vty_ssh_only" in hit(telnet_all)

test_telnet_in_group_is_flagged if "iosxe_vty_ssh_only" in hit(telnet_in_group)

test_ssh_only_is_allowed if not "iosxe_vty_ssh_only" in hit(compliant)

test_global_ntp_is_inherited if not "iosxe_ntp_servers" in hit(global_ntp_only)

# Device-state shape (from scripts/parse_running_config.py): everything sits on the device itself.
device_state_good := {"iosxe": {"devices": [{"name": "SW1", "configuration": {
	"ntp": {"servers": [{"ip": "10.0.0.1"}]},
	"logging": {"hosts": [{"ip": "10.0.0.2"}]},
	"banner": {"login": "Authorised use only"},
	"line": {"vtys": [{"number_from": 0, "number_to": 15, "transport_input": ["ssh"]}]},
}}]}}

device_state_bad := {"iosxe": {"devices": [{"name": "SW1", "configuration": {
	"ntp": {"servers": []},
	"logging": {"hosts": []},
	"banner": {"login": ""},
	"line": {"vtys": [{"number_from": 0, "number_to": 15, "transport_input": ["telnet", "ssh"]}]},
}}]}}

test_device_state_passes if {
	count(hit(device_state_good)) == 0
}

test_device_state_fails_all_rules if {
	hit(device_state_bad) == iosxe.rules
}
