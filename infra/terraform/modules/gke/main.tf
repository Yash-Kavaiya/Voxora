# =============================================================================
# GKE Autopilot Module
# =============================================================================

variable "project_id" {
  type = string
}

variable "region" {
  type = string
}

variable "environment" {
  type = string
}

variable "network" {
  type = string
}

variable "subnetwork" {
  type = string
}

# -----------------------------------------------------------------------------
# GKE Autopilot Cluster
# -----------------------------------------------------------------------------

resource "google_container_cluster" "primary" {
  provider = google-beta

  name     = "voxora-${var.environment}"
  location = var.region
  project  = var.project_id

  # Autopilot mode
  enable_autopilot = true

  network    = var.network
  subnetwork = var.subnetwork

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods"
    services_secondary_range_name = "gke-services"
  }

  # Security
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = "0.0.0.0/0"
      display_name = "All (restrict in production)"
    }
  }

  # Maintenance window - 2 AM IST on Sundays
  maintenance_policy {
    recurring_window {
      start_time = "2024-01-07T20:30:00Z" # Sunday 2 AM IST
      end_time   = "2024-01-08T04:30:00Z" # Sunday 10 AM IST
      recurrence = "FREQ=WEEKLY;BYDAY=SU"
    }
  }

  # Workload Identity
  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  # Binary Authorization
  binary_authorization {
    evaluation_mode = "PROJECT_SINGLETON_POLICY"
  }

  # Logging & Monitoring
  logging_config {
    enable_components = ["SYSTEM_COMPONENTS", "WORKLOADS"]
  }

  monitoring_config {
    enable_components = ["SYSTEM_COMPONENTS"]
    managed_prometheus {
      enabled = true
    }
  }

  # Release channel
  release_channel {
    channel = "REGULAR"
  }

  resource_labels = {
    environment = var.environment
    project     = "voxora"
    managed_by  = "terraform"
  }

  deletion_protection = var.environment == "production" ? true : false
}

# -----------------------------------------------------------------------------
# Workload Identity Service Account
# -----------------------------------------------------------------------------

resource "google_service_account" "workload" {
  account_id   = "voxora-${var.environment}-workload"
  display_name = "Voxora ${var.environment} GKE Workload Identity"
  project      = var.project_id
}

resource "google_project_iam_member" "workload_storage" {
  project = var.project_id
  role    = "roles/storage.objectAdmin"
  member  = "serviceAccount:${google_service_account.workload.email}"
}

resource "google_project_iam_member" "workload_cloudsql" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.workload.email}"
}

resource "google_service_account_iam_member" "workload_identity" {
  service_account_id = google_service_account.workload.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[voxora/voxora-backend]"
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------

output "cluster_name" {
  value = google_container_cluster.primary.name
}

output "cluster_endpoint" {
  value     = google_container_cluster.primary.endpoint
  sensitive = true
}

output "workload_service_account_email" {
  value = google_service_account.workload.email
}
