package nac.meraki

import rego.v1

# Input: the merged Network as Code Meraki data model as JSON
# (scripts/merge_yaml.py data/ > merged-meraki.json).
#
# Path: meraki.domains[].organizations[].networks[].
# Limitation: settings a network inherits from a template are not visible here.
# Rego knows only rule IDs; the control each rule supports lives in OSCAL.

# Rules implemented in this file.
rules := {
	"meraki_ssid_secure_auth",
	"meraki_syslog_configured",
	"meraki_ids_ips_enabled",
}

# WPA modes that still allow WPA1, based on Meraki API values. Edit to match your policy.
weak_wpa := {"WPA1 only", "WPA1 and WPA2"}

all_networks := [{"org": org.name, "net": net} |
	some dom in input.meraki.domains
	some org in dom.organizations
	some net in org.networks
]

ssid_enabled(ssid) if not ssid.enabled == false

weak_ssid(ssid) if ssid.auth_mode == "open"

weak_ssid(ssid) if lower(ssid.encryption_mode) == "wep"

weak_ssid(ssid) if ssid.wpa_encryption_mode in weak_wpa

intrusion_on(net) if net.appliance.security_intrusion.mode in {"detection", "prevention"}

violations contains v if {
	some n in all_networks
	some ssid in n.net.wireless.ssids
	ssid_enabled(ssid)
	weak_ssid(ssid)
	v := {
		"rule": "meraki_ssid_secure_auth",
		"resource": sprintf("%v/%v/%v", [n.org, n.net.name, object.get(ssid, "name", "unnamed")]),
		"message": "SSID is open, or uses WEP or WPA1",
	}
}

violations contains v if {
	some n in all_networks
	count(object.get(n.net, "syslog_servers", [])) == 0
	v := {
		"rule": "meraki_syslog_configured",
		"resource": sprintf("%v/%v", [n.org, n.net.name]),
		"message": "No syslog server defined for this network",
	}
}

violations contains v if {
	some n in all_networks
	"appliance" in object.get(n.net, "product_types", [])
	not intrusion_on(n.net)
	v := {
		"rule": "meraki_ids_ips_enabled",
		"resource": sprintf("%v/%v", [n.org, n.net.name]),
		"message": "appliance.security_intrusion.mode is not set to detection or prevention",
	}
}

summary := {"rules": rules, "violations": violations}
