module "gcp" {
  source              = "../module/gcp"
  environment         = "dev"
  github_environments = ["dev"]

  project                                 = var.project
  region                                  = var.region
  agent_name                              = var.agent_name
  repository_owner                        = var.repository_owner
  repository_name                         = var.repository_name
  registry_cleanup_general_retention_days = var.registry_cleanup_general_retention_days
  registry_cleanup_keep_count             = var.registry_cleanup_keep_count
  registry_cleanup_pr_retention_days      = var.registry_cleanup_pr_retention_days
}

module "github" {
  source      = "../module/github"
  environment = "dev"

  project                                     = var.project
  region                                      = var.region
  zone                                        = var.zone
  google_cloud_location                       = var.google_cloud_location
  agent_name                                  = var.agent_name
  repository_owner                            = var.repository_owner
  repository_name                             = var.repository_name
  artifact_registry_location                  = module.gcp.artifact_registry_location
  artifact_registry_uri                       = module.gcp.artifact_registry_uri
  workload_identity_provider_name             = module.gcp.workload_identity_provider_name
  workload_identity_pool_principal_identifier = module.gcp.workload_identity_pool_principal_identifier
  terraform_state_bucket                      = var.terraform_state_bucket
}

# Repository-wide settings: the dev root is the one every deployment mode applies
resource "github_repository_vulnerability_alerts" "repo" {
  repository = var.repository_name
  enabled    = true
}

resource "github_repository_dependabot_security_updates" "repo" {
  repository = var.repository_name
  enabled    = true

  depends_on = [github_repository_vulnerability_alerts.repo]
}

# Opt-in: a team with its own branch policy leaves this off and manages main by hand.
# The rules come from .github/rulesets/main.json, the file docs/github-setup.md applies
# by hand, so both paths create the same ruleset. Its integration_id 15368 is the GitHub
# Actions app, so only Actions can report the required checks.
locals {
  main_ruleset = jsondecode(file("${path.module}/../../../.github/rulesets/main.json"))
  main_rules   = { for rule in local.main_ruleset.rules : rule.type => try(rule.parameters, {}) }
}

resource "github_repository_ruleset" "main" {
  count = var.protect_main_branch ? 1 : 0

  name        = local.main_ruleset.name
  repository  = var.repository_name
  target      = local.main_ruleset.target
  enforcement = local.main_ruleset.enforcement

  conditions {
    ref_name {
      include = local.main_ruleset.conditions.ref_name.include
      exclude = local.main_ruleset.conditions.ref_name.exclude
    }
  }

  dynamic "bypass_actors" {
    for_each = local.main_ruleset.bypass_actors
    content {
      actor_id    = bypass_actors.value.actor_id
      actor_type  = bypass_actors.value.actor_type
      bypass_mode = bypass_actors.value.bypass_mode
    }
  }

  rules {
    deletion                = contains(keys(local.main_rules), "deletion")
    non_fast_forward        = contains(keys(local.main_rules), "non_fast_forward")
    required_signatures     = contains(keys(local.main_rules), "required_signatures")
    required_linear_history = contains(keys(local.main_rules), "required_linear_history")

    dynamic "pull_request" {
      for_each = [for type, parameters in local.main_rules : parameters if type == "pull_request"]
      content {
        required_approving_review_count   = pull_request.value.required_approving_review_count
        dismiss_stale_reviews_on_push     = pull_request.value.dismiss_stale_reviews_on_push
        require_code_owner_review         = pull_request.value.require_code_owner_review
        require_last_push_approval        = pull_request.value.require_last_push_approval
        required_review_thread_resolution = pull_request.value.required_review_thread_resolution
        allowed_merge_methods             = pull_request.value.allowed_merge_methods
      }
    }

    dynamic "required_status_checks" {
      for_each = [for type, parameters in local.main_rules : parameters if type == "required_status_checks"]
      content {
        strict_required_status_checks_policy = required_status_checks.value.strict_required_status_checks_policy
        do_not_enforce_on_create             = required_status_checks.value.do_not_enforce_on_create

        dynamic "required_check" {
          for_each = required_status_checks.value.required_status_checks
          content {
            context        = required_check.value.context
            integration_id = required_check.value.integration_id
          }
        }
      }
    }
  }

  lifecycle {
    precondition {
      condition = alltrue([for type in keys(local.main_rules) : contains(
        ["deletion", "non_fast_forward", "required_signatures", "required_linear_history", "pull_request", "required_status_checks"],
        type
      )])
      error_message = "A rule type in .github/rulesets/main.json has no mapping in this resource: add it here, or the Terraform ruleset silently drops it."
    }
  }
}
