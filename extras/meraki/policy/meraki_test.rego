package nac.meraki_test

import rego.v1

import data.nac.meraki

hit(inp) := {v.rule | some v in meraki.violations with input as inp}

wrap(net) := {"meraki": {"domains": [{"name": "D", "organizations": [{"name": "O", "networks": [net]}]}]}}

compliant := wrap({
	"name": "N1",
	"product_types": ["appliance", "wireless"],
	"syslog_servers": [{"host": "10.0.0.2", "port": 514}],
	"appliance": {"security_intrusion": {"mode": "prevention"}},
	"wireless": {"ssids": [{
		"name": "CORP",
		"enabled": true,
		"auth_mode": "psk",
		"encryption_mode": "wpa",
		"wpa_encryption_mode": "WPA2 only",
	}]},
})

bare := wrap({"name": "N1", "product_types": ["appliance"]})

open_ssid := wrap({"name": "N1", "syslog_servers": [{"host": "h", "port": 514}], "wireless": {"ssids": [{
	"name": "GUEST",
	"enabled": true,
	"auth_mode": "open",
}]}})

wep_ssid := wrap({"name": "N1", "syslog_servers": [{"host": "h", "port": 514}], "wireless": {"ssids": [{
	"name": "OLD",
	"enabled": true,
	"auth_mode": "psk",
	"encryption_mode": "wep",
}]}})

disabled_open_ssid := wrap({"name": "N1", "syslog_servers": [{"host": "h", "port": 514}], "wireless": {"ssids": [{
	"name": "OFF",
	"enabled": false,
	"auth_mode": "open",
}]}})

ids_disabled := wrap({
	"name": "N1",
	"product_types": ["appliance"],
	"syslog_servers": [{"host": "h", "port": 514}],
	"appliance": {"security_intrusion": {"mode": "disabled"}},
})

test_compliant_network_has_no_violations if count(hit(compliant)) == 0

test_missing_syslog_is_flagged if "meraki_syslog_configured" in hit(bare)

test_missing_ids_is_flagged if "meraki_ids_ips_enabled" in hit(bare)

test_ids_disabled_is_flagged if "meraki_ids_ips_enabled" in hit(ids_disabled)

test_open_ssid_is_flagged if "meraki_ssid_secure_auth" in hit(open_ssid)

test_wep_ssid_is_flagged if "meraki_ssid_secure_auth" in hit(wep_ssid)

test_disabled_open_ssid_is_ignored if not "meraki_ssid_secure_auth" in hit(disabled_open_ssid)
