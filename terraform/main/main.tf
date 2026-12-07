# Read own previous deployment (for docker_image default)
data "terraform_remote_state" "main" {
  backend = "gcs"

  config = {
    bucket = var.terraform_state_bucket
    prefix = "main"
  }
}

locals {
  # Run app service account roles
  app_iam_roles = toset([
    "roles/aiplatform.memoryUser",
    "roles/aiplatform.user",
    "roles/cloudsql.client",
    "roles/cloudsql.instanceUser",
    "roles/logging.logWriter",
    "roles/serviceusage.serviceUsageConsumer",
    "roles/storage.bucketViewer",
    "roles/storage.objectUser",
    "roles/telemetry.metricsWriter",
    "roles/telemetry.tracesWriter",
  ])

  # Prepare for future regional Cloud Run redundancy
  locations = toset([var.region])

  # Cloud Run service environment variables: template wiring, then the per-environment config in env.tf
  run_app_env_selected = local.run_app_env_config[var.environment]
  capture_modes        = ["NO_CONTENT", "EVENT_ONLY", "SPAN_ONLY", "SPAN_AND_EVENT"]
  run_app_env = merge({
    ADK_EXPERIMENTAL_TELEMETRY  = "TRUE"
    AGENT_NAME                  = var.agent_name
    ALLOW_ORIGINS               = jsonencode(["http://127.0.0.1:8000", "http://localhost:8000"]) # Localhost-only for gcloud proxy access (add client service origins when UI is deployed)
    ARTIFACT_SERVICE_URI        = google_storage_bucket.artifact_service.url
    GOOGLE_CLOUD_LOCATION       = var.google_cloud_location
    GOOGLE_CLOUD_PROJECT        = var.project
    GOOGLE_GENAI_USE_ENTERPRISE = "TRUE"
    MEMORY_SERVICE_URI          = "agentengine://${google_vertex_ai_reasoning_engine.session_and_memory.id}"
    OTEL_RESOURCE_ATTRIBUTES    = "service.namespace=${var.environment}"
    RELOAD_AGENTS               = "FALSE"
    SESSION_SERVICE_URI         = "postgresql+asyncpg://${google_sql_user.app.name}:@localhost:5432/${google_sql_database.sessions.name}"
    },
    # ADK's live streaming records content unless told not to, so NO_CONTENT turns that off too
    lookup(local.run_app_env_selected, "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", null) == "NO_CONTENT" ? { ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS = "false" } : {},
    local.run_app_env_selected,
  )

  # Cloud SQL Auth Proxy args — shared between bastion and Cloud Run sidecar
  cloud_sql_proxy_args = [
    google_sql_database_instance.sessions.connection_name,
    "--private-ip",
    "--port=5432",
    "--auto-iam-authn",
    "--structured-logs",
  ]

  # Create a unique Agent resource name per deployment environment
  resource_name = "${var.agent_name}-${var.environment}"

  # Service account ID 30-char limit: truncate prefix to preserve environment suffix
  sa_suffix_app = "-${var.environment}"
  sa_prefix_app = substr(var.agent_name, 0, 30 - length(local.sa_suffix_app))
  sa_id_app     = "${local.sa_prefix_app}${local.sa_suffix_app}"

  # Create labels for billing organization
  labels = {
    application = var.agent_name
    environment = var.environment
  }

  # Recycle docker_image from previous deployment if not provided
  docker_image = coalesce(var.docker_image, try(data.terraform_remote_state.main.outputs.app_deployed_image, null))
}

resource "google_service_account" "app" {
  account_id   = local.sa_id_app
  display_name = "${local.resource_name} Service Account"
  description  = "Service account attached to the ${local.resource_name} Cloud Run service"
}

resource "google_project_iam_member" "app" {
  for_each = local.app_iam_roles
  project  = var.project
  role     = each.key
  member   = google_service_account.app.member
}

resource "google_vertex_ai_reasoning_engine" "session_and_memory" {
  display_name = "${local.resource_name} Sessions and Memory"
  description  = "Managed Session and Memory Bank Service for the ${local.resource_name} app"
  region       = var.region

  # Prevent plan and apply diffs with an empty spec for managed sessions and memory bank only (no runtime code)
  spec {}
}

resource "random_id" "bucket_suffix" {
  byte_length = 4
}

resource "google_storage_bucket" "artifact_service" {
  name     = "${local.resource_name}-artifact-service-${random_id.bucket_suffix.hex}"
  location = "US"

  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }
}

resource "google_cloud_run_v2_service" "app" {
  for_each            = local.locations
  name                = local.resource_name
  location            = each.key
  deletion_protection = false
  launch_stage        = "GA"
  ingress             = "INGRESS_TRAFFIC_ALL"
  labels              = local.labels

  # Service-level scaling (updates without creating new revisions)
  scaling {
    # Set min_instance_count to 1 or more in production to avoid cold start latency
    # min_instance_count = 1
    max_instance_count = 100
  }

  template {
    service_account       = google_service_account.app.email
    timeout               = "300s"
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"

    containers {
      image = local.docker_image

      ports {
        name           = "http1"
        container_port = 8000
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "2Gi"
        }
        # true = Request-based billing, false = instance-based billing
        # https://cloud.google.com/run/docs/configuring/billing-settings#setting
        cpu_idle = true
      }

      startup_probe {
        failure_threshold     = 24
        initial_delay_seconds = 0
        timeout_seconds       = 4
        period_seconds        = 5
        http_get {
          path = "/health"
          port = 8000
        }
      }

      # Runs after startup passes; failing instances stop receiving new requests until they recover
      readiness_probe {
        failure_threshold = 3
        timeout_seconds   = 4
        period_seconds    = 10
        http_get {
          path = "/health"
          port = 8000
        }
      }

      dynamic "env" {
        for_each = local.run_app_env
        content {
          name  = env.key
          value = env.value
        }
      }
    }

    # Cloud SQL Auth Proxy sidecar (no startup probe — Cloud Run restarts on crash)
    containers {
      image = "gcr.io/cloud-sql-connectors/cloud-sql-proxy:2"
      args  = concat(local.cloud_sql_proxy_args, ["--exit-zero-on-sigterm"])
    }

    # Direct VPC egress for Cloud SQL private IP connectivity
    vpc_access {
      network_interfaces {
        network    = google_compute_network.main.id
        subnetwork = google_compute_subnetwork.main.id
      }
      egress = "PRIVATE_RANGES_ONLY"
    }

    # Explicitly set the concurrency (defaults to 80 for CPU >= 1).
    max_instance_request_concurrency = 100
  }

  lifecycle {
    # Checks every environment so a typo in one fails any environment's plan
    precondition {
      condition = alltrue([
        for config in values(local.run_app_env_config) :
        # == stays known for a null value, where contains() would return unknown and skip the check
        anytrue([for mode in local.capture_modes : lookup(config, "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "") == mode])
      ])
      error_message = "Every environment in local.run_app_env_config (env.tf) must set OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT to one of ${join(", ", local.capture_modes)}."
    }
  }
}

# Read Cloud Run service state after resource modification completes to work around GCP API eventual
# consistency - Terraform's dependency graph ensures this data source is read after the resource is
# updated, guaranteeing outputs reflect the actual deployed revision rather than stale cached data.
data "google_cloud_run_v2_service" "app" {
  for_each = local.locations
  name     = google_cloud_run_v2_service.app[each.key].name
  location = each.key
}

# Unpack deployed Cloud Run service environment variables for Terraform output
locals {
  # Select any deployed service — they share env config across regions
  app_service_any = values(data.google_cloud_run_v2_service.app)[0]

  # Filter to the container using the deployed image
  app_container_any = one([for c in local.app_service_any.template[0].containers : c if c.image == local.docker_image])

  # Project the container env objects to a key, value map (secret env values display as empty strings)
  app_environment_variables = { for e in local.app_container_any.env : e.name => e.value }
}
