package terraform.guardrails_test

import rego.v1

import data.terraform.guardrails

open_ssh := {"resource_changes": [{
	"address": "aws_security_group.web",
	"type": "aws_security_group",
	"change": {"actions": ["create"], "after": {
		"ingress": [{"from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]}],
		"tags": {"owner": "team-a"},
	}},
}]}

https_only := {"resource_changes": [{
	"address": "aws_security_group.web",
	"type": "aws_security_group",
	"change": {"actions": ["create"], "after": {
		"ingress": [{"from_port": 443, "to_port": 443, "cidr_blocks": ["0.0.0.0/0"]}],
		"tags": {"owner": "team-a"},
	}},
}]}

plain_volume := {"resource_changes": [{
	"address": "aws_ebs_volume.data",
	"type": "aws_ebs_volume",
	"change": {"actions": ["create"], "after": {"encrypted": false, "tags": {"owner": "team-a"}}},
}]}

good_volume := {"resource_changes": [{
	"address": "aws_ebs_volume.data",
	"type": "aws_ebs_volume",
	"change": {"actions": ["create"], "after": {"encrypted": true, "tags": {"owner": "team-a"}}},
}]}

untagged_bucket := {"resource_changes": [{
	"address": "aws_s3_bucket.logs",
	"type": "aws_s3_bucket",
	"change": {"actions": ["create"], "after": {"tags": {}}},
}]}

deleted_volume := {"resource_changes": [{
	"address": "aws_ebs_volume.old",
	"type": "aws_ebs_volume",
	"change": {"actions": ["delete"], "after": null},
}]}

rules_hit(inp) := {v.rule | some v in guardrails.violations with input as inp}

test_open_ssh_is_flagged if "tf_no_open_ssh" in rules_hit(open_ssh)

test_https_is_allowed if not "tf_no_open_ssh" in rules_hit(https_only)

test_unencrypted_volume_is_flagged if "tf_encrypted_volumes" in rules_hit(plain_volume)

test_encrypted_volume_is_allowed if count(rules_hit(good_volume)) == 0

test_missing_owner_tag_is_flagged if "tf_owner_tag" in rules_hit(untagged_bucket)

test_deleted_resources_are_ignored if count(rules_hit(deleted_volume)) == 0
