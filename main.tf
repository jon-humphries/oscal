# The module configures the `iosxe` provider itself from the `host` of every
# device in the data model. Credentials are read from the environment:
#   IOSXE_USERNAME / IOSXE_PASSWORD   (NETCONF over SSH, port 830)
module "iosxe" {
  # Local GitLab copy of the netascode/terraform-iosxe-nac-iosxe module.
  source = "git::http://198.18.128.201:8088/labuser/netascode.git?ref=main"

  yaml_directories = ["data"]

  # Rendered model (model.yaml) is used by `nac validate` / `nac test`.
  write_model_file = "model.yaml"
}
