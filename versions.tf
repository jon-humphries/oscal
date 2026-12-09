terraform {
  required_version = ">= 1.9.0"

  # GitLab managed Terraform state (HTTP backend). Address and credentials are
  # injected by the pipeline through TF_HTTP_* env vars (see .gitlab-ci.yml).
  backend "http" {}
}
