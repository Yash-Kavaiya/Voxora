# =============================================================================
# Voxora - Terraform Root Module
# =============================================================================
# Infrastructure for Voxora SaaS on GCP (primary) with AWS Route53 for DNS.
# Usage:
#   terraform init
#   terraform plan -var-file=production.tfvars
#   terraform apply -var-file=production.tfvars
# =============================================================================

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 5.0"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  backend "gcs" {
    bucket = "voxora-terraform-state"
    prefix = "terraform/state"
  }
}

# -----------------------------------------------------------------------------
# Providers
# -----------------------------------------------------------------------------

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

provider "google-beta" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "voxora"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

# -----------------------------------------------------------------------------
# Variables
# -----------------------------------------------------------------------------

variable "gcp_project_id" {
  description = "GCP project ID"
  type        = string
}

variable "gcp_region" {
  description = "GCP region for resources"
  type        = string
  default     = "asia-south1" # Mumbai
}

variable "aws_region" {
  description = "AWS region (for Route53 DNS)"
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Environment name (production, staging, development)"
  type        = string
  default     = "production"

  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be production, staging, or development."
  }
}

variable "domain" {
  description = "Primary domain for the application"
  type        = string
  default     = "voxora.ai"
}

# -----------------------------------------------------------------------------
# Networking
# -----------------------------------------------------------------------------

resource "google_compute_network" "main" {
  name                    = "voxora-${var.environment}-vpc"
  auto_create_subnetworks = false
  project                 = var.gcp_project_id
}

resource "google_compute_subnetwork" "main" {
  name          = "voxora-${var.environment}-subnet"
  ip_cidr_range = "10.0.0.0/20"
  region        = var.gcp_region
  network       = google_compute_network.main.id

  secondary_ip_range {
    range_name    = "gke-pods"
    ip_cidr_range = "10.4.0.0/14"
  }

  secondary_ip_range {
    range_name    = "gke-services"
    ip_cidr_range = "10.8.0.0/20"
  }

  private_ip_google_access = true
}

# -----------------------------------------------------------------------------
# Modules
# -----------------------------------------------------------------------------

module "gke" {
  source = "./modules/gke"

  project_id  = var.gcp_project_id
  region      = var.gcp_region
  environment = var.environment
  network     = google_compute_network.main.name
  subnetwork  = google_compute_subnetwork.main.name
}

module "cloud_sql" {
  source = "./modules/cloud-sql"

  project_id  = var.gcp_project_id
  region      = var.gcp_region
  environment = var.environment
  network_id  = google_compute_network.main.id
}

module "gcs" {
  source = "./modules/gcs"

  project_id  = var.gcp_project_id
  region      = var.gcp_region
  environment = var.environment
}

# -----------------------------------------------------------------------------
# Outputs
# -----------------------------------------------------------------------------

output "gke_cluster_name" {
  description = "GKE cluster name"
  value       = module.gke.cluster_name
}

output "gke_cluster_endpoint" {
  description = "GKE cluster endpoint"
  value       = module.gke.cluster_endpoint
  sensitive   = true
}

output "database_connection_name" {
  description = "Cloud SQL connection name"
  value       = module.cloud_sql.connection_name
}

output "recordings_bucket" {
  description = "GCS bucket for call recordings"
  value       = module.gcs.bucket_name
}
