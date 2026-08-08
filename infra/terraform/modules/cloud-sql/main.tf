# =============================================================================
# Cloud SQL PostgreSQL 16 Module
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

variable "network_id" {
  type = string
}

variable "tier" {
  description = "Cloud SQL machine tier"
  type        = string
  default     = "db-custom-2-8192" # 2 vCPU, 8GB RAM
}

variable "disk_size_gb" {
  description = "Disk size in GB"
  type        = number
  default     = 50
}

# -----------------------------------------------------------------------------
# Private Service Connection
# -----------------------------------------------------------------------------

resource "google_compute_global_address" "private_ip" {
  name          = "voxora-${var.environment}-sql-ip"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = var.network_id
  project       = var.project_id
}

resource "google_service_networking_connection" "private_vpc" {
  network                 = var.network_id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip.name]
}

# -----------------------------------------------------------------------------
# Database Password
# -----------------------------------------------------------------------------

resource "random_password" "db_password" {
  length  = 32
  special = true
}

# -----------------------------------------------------------------------------
# Cloud SQL Instance
# -----------------------------------------------------------------------------

resource "google_sql_database_instance" "primary" {
  name             = "voxora-${var.environment}-pg"
  database_version = "POSTGRES_16"
  region           = var.region
  project          = var.project_id

  depends_on = [google_service_networking_connection.private_vpc]

  settings {
    tier              = var.tier
    disk_size         = var.disk_size_gb
    disk_type         = "PD_SSD"
    disk_autoresize   = true
    availability_type = var.environment == "production" ? "REGIONAL" : "ZONAL"

    ip_configuration {
      ipv4_enabled                                  = false
      private_network                               = var.network_id
      enable_private_path_for_google_cloud_services = true
    }

    backup_configuration {
      enabled                        = true
      start_time                     = "02:00" # 2 AM UTC (7:30 AM IST)
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7

      backup_retention_settings {
        retained_backups = 30
        retention_unit   = "COUNT"
      }
    }

    maintenance_window {
      day          = 7 # Sunday
      hour         = 3 # 3 AM UTC
      update_track = "stable"
    }

    database_flags {
      name  = "log_checkpoints"
      value = "on"
    }

    database_flags {
      name  = "log_connections"
      value = "on"
    }

    database_flags {
      name  = "log_disconnections"
      value = "on"
    }

    database_flags {
      name  = "log_lock_waits"
      value = "on"
    }

    database_flags {
      name  = "log_min_duration_statement"
      value = "1000" # Log queries > 1s
    }

    database_flags {
      name  = "max_connections"
      value = "200"
    }

    insights_config {
      query_insights_enabled  = true
      query_plans_per_minute  = 5
      query_string_length     = 4096
      record_application_tags = true
      record_client_address   = true
    }

    user_labels = {
      environment = var.environment
      project     = "voxora"
      managed_by  = "terraform"
    }
  }

  deletion_protection = var.environment == "production" ? true : false
}

# -----------------------------------------------------------------------------
# Database & User
# -----------------------------------------------------------------------------

resource "google_sql_database" "voxora" {
  name     = "voxora"
  instance = google_sql_database_instance.primary.name
  project  = var.project_id
}

resource "google_sql_user" "voxora" {
  name     = "voxora"
  instance = google_sql_database_instance.primary.name
  password = random_password.db_password.result
  project  = var.project_id
}

# -----------------------------------------------------------------------------
# Read Replica (Production only)
# -----------------------------------------------------------------------------

resource "google_sql_database_instance" "read_replica" {
  count = var.environment == "production" ? 1 : 0

  name                 = "voxora-${var.environment}-pg-replica"
  database_version     = "POSTGRES_16"
  region               = var.region
  project              = var.project_id
  master_instance_name = google_sql_database_instance.primary.name

  replica_configuration {
    failover_target = false
  }

  settings {
    tier            = var.tier
    disk_size       = var.disk_size_gb
    disk_type       = "PD_SSD"
    disk_autoresize = true

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.network_id
    }

    user_labels = {
      environment = var.environment
      project     = "voxora"
      managed_by  = "terraform"
      role        = "read-replica"
    }
  }

  deletion_protection = true
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------

output "connection_name" {
  value = google_sql_database_instance.primary.connection_name
}

output "private_ip" {
  value = google_sql_database_instance.primary.private_ip_address
}

output "database_name" {
  value = google_sql_database.voxora.name
}

output "database_user" {
  value = google_sql_user.voxora.name
}

output "database_password" {
  value     = random_password.db_password.result
  sensitive = true
}
