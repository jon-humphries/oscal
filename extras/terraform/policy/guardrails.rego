package terraform.guardrails

import rego.v1

# Input: the JSON from `terraform show -json tfplan`.
# Rego only knows RULE IDs. Which control a rule supports lives in OSCAL
# (oscal/component-definition.json), so compliance can change without editing code.

# Every rule ID this file implements. scripts/report.py checks this list
# against the rule IDs in the OSCAL file.
rules := {"tf_no_open_ssh", "tf_encrypted_volumes", "tf_owner_tag"}

# Resource types that must have an owner tag.
tagged_types := {"aws_instance", "aws_ebs_volume", "aws_s3_bucket"}

# Ignore resources the plan is about to delete.
active(rc) if not "delete" in rc.change.actions

violations contains v if {
	some rc in input.resource_changes
	active(rc)
	rc.type == "aws_security_group"
	some ing in rc.change.after.ingress
	"0.0.0.0/0" in ing.cidr_blocks
	ing.from_port <= 22
	ing.to_port >= 22
	v := {
		"rule": "tf_no_open_ssh",
		"resource": rc.address,
		"message": "SSH (port 22) is open to 0.0.0.0/0",
	}
}

violations contains v if {
	some rc in input.resource_changes
	active(rc)
	rc.type == "aws_ebs_volume"
	not rc.change.after.encrypted == true
	v := {
		"rule": "tf_encrypted_volumes",
		"resource": rc.address,
		"message": "EBS volume is not encrypted",
	}
}

violations contains v if {
	some rc in input.resource_changes
	active(rc)
	rc.type in tagged_types
	not rc.change.after.tags.owner
	v := {
		"rule": "tf_owner_tag",
		"resource": rc.address,
		"message": "Missing required tag: owner",
	}
}

# One object for the pipeline to read: `opa eval ... data.terraform.guardrails.summary`
summary := {"rules": rules, "violations": violations}
