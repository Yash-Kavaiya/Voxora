# =============================================================================
# GCS Module - Call Recordings & Assets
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

variable "retention_days" {
  description = "Days to retain recordings before transitioning to Coldline"
  type        = number
  default     = 90
}

# -----------------------------------------------------------------------------
# Call Recordings Bucket
# -----------------------------------------------------------------------------

resource "google_storage_bucket" "recordings" {
  name     = "voxora-${var.environment}-recordings-${var.project_id}"
  location = var.region
  project  = var.project_id

  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = var.retention_days
    }
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
  }

  lifecycle_rule {
    condition {
      age = 365
    }
    action {
      type          = "SetStorageClass"
      storage_class = "ARCHIVE"
    }
  }

  lifecycle_rule {
    condition {
      num_newer_versions = 3
    }
    action {
      type = "Delete"
    }
  }

  cors {
    origin          = ["https://app.voxora.ai"]
    method          = ["GET", "HEAD"]
    response_header = ["Content-Type", "Content-Disposition"]
    max_age_seconds = 3600
  }

  labels = {
    environment = var.environment
    project     = "voxora"
    managed_by  = "terraform"
    data_type   = "recordings"
  }
}

# -----------------------------------------------------------------------------
# Temporary Uploads Bucket
# -----------------------------------------------------------------------------

resource "google_storage_bucket" "uploads" {
  name     = "voxora-${var.environment}-uploads-${var.project_id}"
  location = var.region
  project  = var.project_id

  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # Auto-delete temp uploads after 24 hours
  lifecycle_rule {
    condition {
      age = 1
    }
    action {
      type = "Delete"
    }
  }

  labels = {
    environment = var.environment
    project     = "voxora"
    managed_by  = "terraform"
    data_type   = "temp-uploads"
  }
}

# -----------------------------------------------------------------------------
# IAM - Backend Service Account Access
# -----------------------------------------------------------------------------

resource "google_storage_bucket_iam_member" "recordings_admin" {
  bucket = google_storage_bucket.recordings.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:voxora-${var.environment}-workload@${var.project_id}.iam.gserviceaccount.com"
}

resource "google_storage_bucket_iam_member" "uploads_admin" {
  bucket = google_storage_bucket.uploads.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:voxora-${var.environment}-workload@${var.project_id}.iam.gserviceaccount.com"
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------

output "bucket_name" {
  value = google_storage_bucket.recordings.name
}

output "bucket_url" {
  value = google_storage_bucket.recordings.url
}

output "uploads_bucket_name" {
  value = google_storage_bucket.uploads.name
}
