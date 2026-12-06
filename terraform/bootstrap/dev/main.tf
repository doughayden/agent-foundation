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

# Opt-in: a team with its own branch policy leaves this off and manages main by hand
resource "github_repository_ruleset" "main" {
  count = var.protect_main_branch ? 1 : 0

  name        = "main"
  repository  = var.repository_name
  target      = "branch"
  enforcement = "active"

  conditions {
    ref_name {
      include = ["~DEFAULT_BRANCH"]
      exclude = []
    }
  }

  # Allow repository admins to bypass
  bypass_actors {
    actor_id    = 5
    actor_type  = "RepositoryRole"
    bypass_mode = "always"
  }

  rules {
    deletion                = true
    non_fast_forward        = true
    required_signatures     = true
    required_linear_history = true

    pull_request {
      required_approving_review_count   = 1
      dismiss_stale_reviews_on_push     = true
      require_code_owner_review         = true
      require_last_push_approval        = false
      required_review_thread_resolution = false
      allowed_merge_methods             = ["squash"]
    }

    # integration_id 15368 is the GitHub Actions app, so only Actions can report these checks
    required_status_checks {
      strict_required_status_checks_policy = true
      do_not_enforce_on_create             = false

      required_check {
        context        = "status"
        integration_id = 15368
      }

      required_check {
        context        = "title"
        integration_id = 15368
      }
    }
  }
}
