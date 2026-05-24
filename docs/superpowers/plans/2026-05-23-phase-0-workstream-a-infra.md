# Phase 0 — Workstream A (Infra) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up multi-cloud (GKE + EKS in Mumbai), cross-cloud Postgres with async standby, self-hosted observability (Tempo+Loki+Mimir), secrets via External Secrets Operator, GitOps deploys via ArgoCD, and the failover drill — all from code in Terraform + Helm.

**Architecture:** Two equal-weight regional clusters (GKE Autopilot `asia-south1`, EKS `ap-south-1`). One Cloud SQL Postgres 16 primary on GCP replicating logically into one RDS Postgres 16 standby on AWS. Cloudflare WAF + DNS in front. Observability runs in both clusters and federates in Grafana. Apps are deployed by ArgoCD watching a `deploy/` config repo.

**Tech Stack:** Terraform >= 1.10, GKE Autopilot, EKS + Karpenter, Cloud SQL, RDS, GCS, S3, Cloudflare, Helm, ArgoCD, External Secrets Operator, OpenTelemetry Collector, Tempo, Loki, Mimir, Grafana, Sentry (managed), GitHub Actions, cosign.

**Reference:** [Phase 0 design spec §7](../specs/2026-05-23-phase-0-foundation-slice-design.md).

---

## File Structure

```
infra/
  .terraform-version            # 1.10
  modules/
    gke/                        # Reusable GKE Autopilot cluster module
    eks/                        # Reusable EKS + Karpenter module
    cloud_sql_postgres/         # Cloud SQL Postgres 16 with logical-replication enabled
    rds_postgres_standby/       # RDS Postgres 16 set up as pglogical subscriber
    gcs_bucket/
    s3_bucket/
    cloudflare_dns_waf/
    secrets_sync/               # Tiny job mirroring GCP Secret Manager → AWS Secrets Manager
  envs/
    staging/
      gcp/
        main.tf
        backend.tf
        terraform.tfvars
      aws/
        main.tf
        backend.tf
        terraform.tfvars
      shared/
        main.tf                 # Cloudflare + cross-cloud VPN
    prod/
      gcp/
      aws/
      shared/
  network/
    vpn.tf                      # HA VPN ↔ Transit Gateway (cross-cloud private)
deploy/
  argocd/
    bootstrap/                  # ArgoCD install manifests
    apps/
      voxora-backend.yaml       # Application CRDs (one per service per cluster)
      voxora-frontend.yaml
      observability.yaml
      external-secrets.yaml
  helm-values/
    observability/
      tempo-values.yaml
      loki-values.yaml
      mimir-values.yaml
      grafana-values.yaml
      otel-collector-values.yaml
      promtail-values.yaml
    external-secrets/
      gcp-values.yaml
      aws-values.yaml
    voxora-backend/
      base-values.yaml
      gcp-values.yaml
      aws-values.yaml
    voxora-frontend/
      base-values.yaml
      gcp-values.yaml
      aws-values.yaml
  k8s-manifests/
    voxora-backend/
      base/
      overlays/{gcp,aws}/
    voxora-frontend/
      base/
      overlays/{gcp,aws}/
runbooks/
  db-failover.md
  cluster-failover.md
  cert-rotation.md
  secret-rotation.md
.github/workflows/
  terraform-plan.yml
  terraform-apply.yml
  build-and-push.yml
  argocd-sync.yml
  security-scan.yml
```

---

## Task 1: Repo scaffolding + Terraform backend bootstrap

**Files:**
- Create: `infra/.terraform-version`
- Create: `infra/envs/staging/gcp/backend.tf`
- Create: `infra/envs/staging/aws/backend.tf`
- Create: `infra/README.md`

- [ ] **Step 1: Pin Terraform**

`infra/.terraform-version`:
```
1.10.0
```

- [ ] **Step 2: Create GCS state backend by hand (chicken-and-egg)**

```bash
gcloud auth login
PROJECT=voxora-staging-gcp
gcloud projects create $PROJECT --name="Voxora Staging GCP"
gcloud config set project $PROJECT
gcloud services enable storage.googleapis.com
gsutil mb -l asia-south1 gs://voxora-tf-state-staging-gcp
gsutil versioning set on gs://voxora-tf-state-staging-gcp
```

- [ ] **Step 3: Create S3 state backend by hand**

```bash
AWS_PROFILE=voxora-staging aws s3api create-bucket \
  --bucket voxora-tf-state-staging-aws \
  --region ap-south-1 \
  --create-bucket-configuration LocationConstraint=ap-south-1
aws s3api put-bucket-versioning --bucket voxora-tf-state-staging-aws \
  --versioning-configuration Status=Enabled
aws dynamodb create-table --table-name voxora-tf-locks-staging \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST --region ap-south-1
```

- [ ] **Step 4: Wire backend files**

`infra/envs/staging/gcp/backend.tf`:
```hcl
terraform {
  required_version = ">= 1.10"
  backend "gcs" {
    bucket = "voxora-tf-state-staging-gcp"
    prefix = "staging/gcp"
  }
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}
```

`infra/envs/staging/aws/backend.tf`:
```hcl
terraform {
  required_version = ">= 1.10"
  backend "s3" {
    bucket         = "voxora-tf-state-staging-aws"
    key            = "staging/aws/terraform.tfstate"
    region         = "ap-south-1"
    dynamodb_table = "voxora-tf-locks-staging"
    encrypt        = true
  }
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}
```

- [ ] **Step 5: Commit**

```bash
git add infra/
git commit -m "feat(infra): scaffold Terraform repo with GCS + S3 state backends"
```

---

## Task 2: GKE Autopilot module + staging cluster

**Files:**
- Create: `infra/modules/gke/main.tf`
- Create: `infra/modules/gke/variables.tf`
- Create: `infra/modules/gke/outputs.tf`
- Create: `infra/envs/staging/gcp/main.tf`

- [ ] **Step 1: GKE module**

`infra/modules/gke/variables.tf`:
```hcl
variable "project_id" { type = string }
variable "region" { type = string }
variable "cluster_name" { type = string }
variable "network" { type = string }
variable "subnetwork" { type = string }
```

`infra/modules/gke/main.tf`:
```hcl
resource "google_container_cluster" "this" {
  name                = var.cluster_name
  location            = var.region
  project             = var.project_id
  enable_autopilot    = true
  deletion_protection = false

  network    = var.network
  subnetwork = var.subnetwork

  release_channel { channel = "REGULAR" }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  ip_allocation_policy {}

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }
}
```

`infra/modules/gke/outputs.tf`:
```hcl
output "name" { value = google_container_cluster.this.name }
output "endpoint" { value = google_container_cluster.this.endpoint, sensitive = true }
output "ca_certificate" { value = google_container_cluster.this.master_auth[0].cluster_ca_certificate, sensitive = true }
```

- [ ] **Step 2: Staging GCP wiring**

`infra/envs/staging/gcp/main.tf`:
```hcl
provider "google" {
  project = var.project_id
  region  = var.region
}

variable "project_id" { default = "voxora-staging-gcp" }
variable "region"     { default = "asia-south1" }

resource "google_compute_network" "main" {
  name                    = "voxora-staging-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "main" {
  name          = "voxora-staging-subnet"
  ip_cidr_range = "10.10.0.0/20"
  region        = var.region
  network       = google_compute_network.main.id

  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.20.0.0/16"
  }
  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.30.0.0/20"
  }
}

module "gke" {
  source       = "../../../modules/gke"
  project_id   = var.project_id
  region       = var.region
  cluster_name = "voxora-staging"
  network      = google_compute_network.main.name
  subnetwork   = google_compute_subnetwork.main.name
}
```

- [ ] **Step 3: Apply + smoke-check**

```bash
cd infra/envs/staging/gcp
terraform init
terraform plan -out=tfplan
terraform apply tfplan
gcloud container clusters get-credentials voxora-staging --region asia-south1
kubectl get nodes
```
Expected: cluster up, `kubectl get nodes` returns Autopilot nodes (may be 0 until first workload).

- [ ] **Step 4: Commit**

```bash
git add infra/
git commit -m "feat(infra): GKE Autopilot module + staging cluster in asia-south1"
```

---

## Task 3: EKS module + staging cluster + Karpenter

**Files:**
- Create: `infra/modules/eks/main.tf`
- Create: `infra/modules/eks/variables.tf`
- Create: `infra/modules/eks/outputs.tf`
- Create: `infra/envs/staging/aws/main.tf`

- [ ] **Step 1: EKS module**

`infra/modules/eks/variables.tf`:
```hcl
variable "region" { type = string }
variable "cluster_name" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "kubernetes_version" { type = string, default = "1.31" }
```

`infra/modules/eks/main.tf`:
```hcl
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = var.cluster_name
  cluster_version = var.kubernetes_version
  vpc_id          = var.vpc_id
  subnet_ids      = var.subnet_ids

  enable_irsa = true
  enable_cluster_creator_admin_permissions = true

  cluster_endpoint_public_access = true   # Phase 0 — tighten in Track A
  cluster_endpoint_private_access = true

  eks_managed_node_groups = {
    bootstrap = {
      desired_size = 2
      min_size     = 2
      max_size     = 4
      instance_types = ["t3.medium"]
    }
  }
}

# Karpenter — for app workload autoscaling beyond bootstrap nodes
module "karpenter" {
  source  = "terraform-aws-modules/eks/aws//modules/karpenter"
  version = "~> 20.0"

  cluster_name = module.eks.cluster_name
  irsa_oidc_provider_arn = module.eks.oidc_provider_arn
}
```

`infra/modules/eks/outputs.tf`:
```hcl
output "cluster_name" { value = module.eks.cluster_name }
output "oidc_provider_arn" { value = module.eks.oidc_provider_arn }
output "cluster_endpoint" { value = module.eks.cluster_endpoint, sensitive = true }
```

- [ ] **Step 2: Staging AWS wiring**

`infra/envs/staging/aws/main.tf`:
```hcl
provider "aws" {
  region = "ap-south-1"
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
  name    = "voxora-staging-vpc"
  cidr    = "10.50.0.0/16"
  azs     = ["ap-south-1a", "ap-south-1b", "ap-south-1c"]
  private_subnets = ["10.50.1.0/24", "10.50.2.0/24", "10.50.3.0/24"]
  public_subnets  = ["10.50.101.0/24", "10.50.102.0/24", "10.50.103.0/24"]
  enable_nat_gateway = true
}

module "eks" {
  source       = "../../../modules/eks"
  region       = "ap-south-1"
  cluster_name = "voxora-staging"
  vpc_id       = module.vpc.vpc_id
  subnet_ids   = module.vpc.private_subnets
}
```

- [ ] **Step 3: Apply + smoke-check**

```bash
cd infra/envs/staging/aws
terraform init
terraform apply -auto-approve
aws eks update-kubeconfig --name voxora-staging --region ap-south-1
kubectl get nodes
```

- [ ] **Step 4: Commit**

```bash
git add infra/
git commit -m "feat(infra): EKS module + Karpenter + staging cluster in ap-south-1"
```

---

## Task 4: Cloud SQL Postgres primary

**Files:**
- Create: `infra/modules/cloud_sql_postgres/main.tf`
- Create: `infra/modules/cloud_sql_postgres/variables.tf`
- Create: `infra/modules/cloud_sql_postgres/outputs.tf`
- Modify: `infra/envs/staging/gcp/main.tf`

- [ ] **Step 1: Module**

`infra/modules/cloud_sql_postgres/variables.tf`:
```hcl
variable "project_id" { type = string }
variable "region" { type = string }
variable "instance_name" { type = string }
variable "database_name" { type = string }
variable "tier" { type = string, default = "db-custom-2-7680" }
variable "vpc_self_link" { type = string }
```

`infra/modules/cloud_sql_postgres/main.tf`:
```hcl
resource "google_compute_global_address" "private_ip" {
  name          = "${var.instance_name}-private-ip"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = var.vpc_self_link
}

resource "google_service_networking_connection" "private_vpc" {
  network                 = var.vpc_self_link
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip.name]
}

resource "google_sql_database_instance" "main" {
  name                = var.instance_name
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = true

  depends_on = [google_service_networking_connection.private_vpc]

  settings {
    tier              = var.tier
    availability_type = "REGIONAL"   # HA in primary region
    disk_size         = 50
    disk_autoresize   = true

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.vpc_self_link
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }

    database_flags {
      name  = "cloudsql.logical_decoding"
      value = "on"
    }
    database_flags {
      name  = "max_replication_slots"
      value = "10"
    }
    database_flags {
      name  = "max_wal_senders"
      value = "10"
    }
  }
}

resource "google_sql_database" "voxora" {
  name     = var.database_name
  instance = google_sql_database_instance.main.name
}

resource "random_password" "app_user" {
  length  = 32
  special = true
}

resource "google_sql_user" "app" {
  name     = "voxora_app"
  instance = google_sql_database_instance.main.name
  password = random_password.app_user.result
}

resource "random_password" "replicator" {
  length  = 32
  special = true
}

resource "google_sql_user" "replicator" {
  name     = "voxora_repl"
  instance = google_sql_database_instance.main.name
  password = random_password.replicator.result
}
```

`infra/modules/cloud_sql_postgres/outputs.tf`:
```hcl
output "private_ip_address" { value = google_sql_database_instance.main.private_ip_address }
output "connection_name" { value = google_sql_database_instance.main.connection_name }
output "app_user_password" { value = random_password.app_user.result, sensitive = true }
output "replicator_password" { value = random_password.replicator.result, sensitive = true }
```

- [ ] **Step 2: Wire into staging GCP**

Append to `infra/envs/staging/gcp/main.tf`:
```hcl
module "postgres_primary" {
  source        = "../../../modules/cloud_sql_postgres"
  project_id    = var.project_id
  region        = var.region
  instance_name = "voxora-staging-pg-primary"
  database_name = "voxora"
  vpc_self_link = google_compute_network.main.self_link
}

output "pg_private_ip" { value = module.postgres_primary.private_ip_address }
```

- [ ] **Step 3: Apply + commit**

```bash
cd infra/envs/staging/gcp
terraform apply -auto-approve
git add infra/
git commit -m "feat(infra): Cloud SQL Postgres 16 primary with logical replication enabled"
```

---

## Task 5: RDS Postgres standby (subscriber)

**Files:**
- Create: `infra/modules/rds_postgres_standby/main.tf`
- Create: `infra/modules/rds_postgres_standby/variables.tf`
- Modify: `infra/envs/staging/aws/main.tf`

- [ ] **Step 1: Module**

`infra/modules/rds_postgres_standby/variables.tf`:
```hcl
variable "identifier" { type = string }
variable "instance_class" { type = string, default = "db.t4g.medium" }
variable "vpc_security_group_ids" { type = list(string) }
variable "subnet_ids" { type = list(string) }
variable "publisher_host" { type = string }
variable "publisher_replicator_password" { type = string, sensitive = true }
```

`infra/modules/rds_postgres_standby/main.tf`:
```hcl
resource "aws_db_subnet_group" "this" {
  name       = "${var.identifier}-subnets"
  subnet_ids = var.subnet_ids
}

resource "aws_db_parameter_group" "pglogical" {
  name   = "${var.identifier}-pglogical"
  family = "postgres16"

  parameter {
    name  = "shared_preload_libraries"
    value = "pglogical"
    apply_method = "pending-reboot"
  }
  parameter {
    name  = "rds.logical_replication"
    value = "1"
    apply_method = "pending-reboot"
  }
  parameter {
    name  = "wal_level"
    value = "logical"
    apply_method = "pending-reboot"
  }
}

resource "random_password" "admin" {
  length  = 32
  special = true
}

resource "aws_db_instance" "this" {
  identifier              = var.identifier
  engine                  = "postgres"
  engine_version          = "16"
  instance_class          = var.instance_class
  allocated_storage       = 50
  max_allocated_storage   = 500
  storage_encrypted       = true
  username                = "voxora_admin"
  password                = random_password.admin.result
  db_subnet_group_name    = aws_db_subnet_group.this.name
  vpc_security_group_ids  = var.vpc_security_group_ids
  parameter_group_name    = aws_db_parameter_group.pglogical.name
  skip_final_snapshot     = false
  final_snapshot_identifier = "${var.identifier}-final"
  backup_retention_period = 7
  multi_az                = true
  deletion_protection     = true
  publicly_accessible     = false
}

# Subscriber setup is a post-provision script (not Terraform — see runbook).
output "endpoint" { value = aws_db_instance.this.endpoint }
output "admin_password" { value = random_password.admin.result, sensitive = true }
```

- [ ] **Step 2: Wire into staging AWS**

Append to `infra/envs/staging/aws/main.tf`:
```hcl
resource "aws_security_group" "rds" {
  name   = "voxora-staging-rds-sg"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port = 5432
    to_port   = 5432
    protocol  = "tcp"
    cidr_blocks = ["10.0.0.0/8"]   # private VPN reachability
  }
}

module "postgres_standby" {
  source                        = "../../../modules/rds_postgres_standby"
  identifier                    = "voxora-staging-pg-standby"
  vpc_security_group_ids        = [aws_security_group.rds.id]
  subnet_ids                    = module.vpc.private_subnets
  publisher_host                = ""   # filled after cross-cloud VPN; placeholder until Task 6
  publisher_replicator_password = ""
}
```

- [ ] **Step 3: Apply + commit**

```bash
cd infra/envs/staging/aws && terraform apply -auto-approve
git add infra/
git commit -m "feat(infra): RDS Postgres 16 standby with pglogical parameter group"
```

---

## Task 6: Cross-cloud private VPN (HA VPN ↔ Transit Gateway)

**Files:**
- Create: `infra/network/vpn.tf`
- Create: `infra/network/README.md`

- [ ] **Step 1: Implement HA VPN endpoint on GCP side**

`infra/network/vpn.tf` — GCP side:
```hcl
resource "google_compute_ha_vpn_gateway" "this" {
  name    = "voxora-staging-ha-vpn"
  region  = var.region
  network = var.gcp_network_self_link
}

resource "google_compute_router" "this" {
  name    = "voxora-staging-vpn-router"
  region  = var.region
  network = var.gcp_network_self_link
  bgp { asn = 64514 }
}
# (truncated for brevity — full BGP peer + tunnel definitions follow standard GCP HA VPN docs)
```

AWS side:
```hcl
resource "aws_customer_gateway" "gcp_left" {
  bgp_asn    = 64514
  ip_address = google_compute_ha_vpn_gateway.this.vpn_interfaces[0].ip_address
  type       = "ipsec.1"
}

resource "aws_vpn_gateway" "this" {
  vpc_id = var.aws_vpc_id
}

resource "aws_vpn_connection" "to_gcp" {
  customer_gateway_id = aws_customer_gateway.gcp_left.id
  vpn_gateway_id      = aws_vpn_gateway.this.id
  type                = "ipsec.1"
}
```

- [ ] **Step 2: Apply + verify reachability**

```bash
cd infra/network && terraform apply -auto-approve
# from any GCP VM in the VPC:
ping <rds-endpoint-private-ip>   # should reach AWS RDS over VPN
```

- [ ] **Step 3: Finish RDS subscriber wiring**

Re-apply staging AWS module with `publisher_host` filled in from Cloud SQL private IP and `publisher_replicator_password` from the GCP module output (sourced via `terraform_remote_state`).

- [ ] **Step 4: Set up pglogical subscription (runbook step, not Terraform)**

Run from a bastion in the AWS VPC (psql against RDS standby):
```sql
CREATE EXTENSION pglogical;
SELECT pglogical.create_node(
  node_name := 'voxora_standby',
  dsn := 'host=<rds-endpoint> port=5432 dbname=voxora user=voxora_admin password=<pw>'
);
SELECT pglogical.create_subscription(
  subscription_name := 'voxora_sub_from_gcp',
  provider_dsn := 'host=<cloud-sql-private-ip> port=5432 dbname=voxora user=voxora_repl password=<repl-pw>',
  replication_sets := ARRAY['default','default_insert_only','ddl_sql'],
  synchronize_structure := true
);
```

Commit the script as `runbooks/db-replication-setup.sql`.

- [ ] **Step 5: Commit**

```bash
git add infra/network/ runbooks/db-replication-setup.sql
git commit -m "feat(infra): HA VPN cross-cloud + pglogical subscriber bootstrap script"
```

---

## Task 7: Object storage (GCS + S3) + storage transfer mirror

**Files:**
- Create: `infra/modules/gcs_bucket/main.tf`
- Create: `infra/modules/s3_bucket/main.tf`
- Modify: `infra/envs/staging/gcp/main.tf`
- Modify: `infra/envs/staging/aws/main.tf`

- [ ] **Step 1: GCS module**

`infra/modules/gcs_bucket/main.tf`:
```hcl
variable "name" { type = string }
variable "location" { type = string }

resource "google_storage_bucket" "this" {
  name                        = var.name
  location                    = var.location
  uniform_bucket_level_access = true
  versioning { enabled = true }
  lifecycle_rule {
    condition { age = 365 }
    action { type = "SetStorageClass", storage_class = "COLDLINE" }
  }
}

output "name" { value = google_storage_bucket.this.name }
```

- [ ] **Step 2: S3 module**

`infra/modules/s3_bucket/main.tf`:
```hcl
variable "name" { type = string }

resource "aws_s3_bucket" "this" {
  bucket = var.name
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

output "name" { value = aws_s3_bucket.this.id }
```

- [ ] **Step 3: Wire + apply**

Add to staging GCP and AWS env files:
```hcl
module "recordings_gcs" {
  source   = "../../../modules/gcs_bucket"
  name     = "voxora-staging-recordings"
  location = "ASIA-SOUTH1"
}
```
```hcl
module "recordings_s3_mirror" {
  source = "../../../modules/s3_bucket"
  name   = "voxora-staging-recordings-mirror"
}
```

- [ ] **Step 4: Storage Transfer Service (GCS → S3, hourly)**

Add to staging GCP env:
```hcl
resource "google_storage_transfer_job" "to_s3" {
  description = "voxora recordings GCS->S3 mirror"
  project     = var.project_id
  schedule {
    schedule_start_date { year = 2026 month = 5 day = 23 }
    repeat_interval     = "3600s"
  }
  transfer_spec {
    gcs_data_source { bucket_name = module.recordings_gcs.name }
    aws_s3_data_sink {
      bucket_name = "voxora-staging-recordings-mirror"
      aws_access_key {
        access_key_id     = var.transfer_aws_access_key_id
        secret_access_key = var.transfer_aws_secret_access_key
      }
    }
  }
}
```

- [ ] **Step 5: Apply + commit**

```bash
cd infra/envs/staging/gcp && terraform apply -auto-approve
cd ../aws && terraform apply -auto-approve
git add infra/
git commit -m "feat(infra): GCS bucket + S3 mirror + hourly Storage Transfer Service"
```

---

## Task 8: Secrets — GCP Secret Manager + AWS mirror + External Secrets Operator

**Files:**
- Create: `infra/modules/secrets_sync/main.tf`
- Create: `deploy/helm-values/external-secrets/gcp-values.yaml`
- Create: `deploy/helm-values/external-secrets/aws-values.yaml`
- Create: `deploy/argocd/apps/external-secrets.yaml`

- [ ] **Step 1: Create Secret Manager entries in GCP**

```bash
gcloud secrets create voxora-vobiz-api-key --replication-policy=automatic
gcloud secrets create voxora-vobiz-webhook-secret --replication-policy=automatic
gcloud secrets create voxora-vapi-api-key --replication-policy=automatic
gcloud secrets create voxora-vapi-webhook-secret --replication-policy=automatic
gcloud secrets create voxora-retell-api-key --replication-policy=automatic
gcloud secrets create voxora-retell-webhook-secret --replication-policy=automatic
gcloud secrets create voxora-bolna-api-key --replication-policy=automatic
gcloud secrets create voxora-bolna-webhook-secret --replication-policy=automatic
gcloud secrets create voxora-database-url --replication-policy=automatic
gcloud secrets create voxora-redis-url --replication-policy=automatic
gcloud secrets create voxora-sentry-dsn --replication-policy=automatic
# echo <real-value> | gcloud secrets versions add <name> --data-file=-
```

- [ ] **Step 2: Install External Secrets Operator on both clusters (via Helm)**

`deploy/helm-values/external-secrets/gcp-values.yaml`:
```yaml
installCRDs: true
serviceAccount:
  annotations:
    iam.gke.io/gcp-service-account: voxora-eso@voxora-staging-gcp.iam.gserviceaccount.com
```

`deploy/helm-values/external-secrets/aws-values.yaml`:
```yaml
installCRDs: true
serviceAccount:
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::ACCOUNT:role/voxora-eso
```

```bash
helm repo add external-secrets https://charts.external-secrets.io
helm upgrade --install external-secrets external-secrets/external-secrets \
  -n external-secrets --create-namespace -f deploy/helm-values/external-secrets/gcp-values.yaml \
  --kube-context gke_voxora-staging-gcp_asia-south1_voxora-staging
helm upgrade --install external-secrets external-secrets/external-secrets \
  -n external-secrets --create-namespace -f deploy/helm-values/external-secrets/aws-values.yaml \
  --kube-context arn:aws:eks:ap-south-1:ACCOUNT:cluster/voxora-staging
```

- [ ] **Step 3: ClusterSecretStore + ExternalSecret examples**

`deploy/k8s-manifests/voxora-backend/base/external-secrets.yaml`:
```yaml
apiVersion: external-secrets.io/v1beta1
kind: ClusterSecretStore
metadata:
  name: gcp-secret-manager
spec:
  provider:
    gcpsm:
      projectID: voxora-staging-gcp
      auth:
        workloadIdentity:
          clusterLocation: asia-south1
          clusterName: voxora-staging
          serviceAccountRef:
            name: external-secrets
            namespace: external-secrets
---
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: voxora-backend-secrets
  namespace: voxora
spec:
  refreshInterval: 1h
  secretStoreRef:
    kind: ClusterSecretStore
    name: gcp-secret-manager
  target:
    name: voxora-backend-secrets
    creationPolicy: Owner
  dataFrom:
    - extract:
        key: voxora-vobiz-api-key
    - extract:
        key: voxora-vapi-api-key
    - extract:
        key: voxora-database-url
    - extract:
        key: voxora-redis-url
```

- [ ] **Step 4: AWS mirror via lightweight sync job**

`infra/modules/secrets_sync/main.tf` (Cloud Run job that mirrors changed secrets to AWS Secrets Manager nightly + on-demand). Implementation: a 60-line Python container that uses ADC + `boto3.client('secretsmanager').create_or_update_secret`. Commit the container source under `tools/secrets-sync/`.

- [ ] **Step 5: Commit**

```bash
git add infra/ deploy/
git commit -m "feat(infra): External Secrets Operator on both clusters + GCP→AWS secrets sync"
```

---

## Task 9: ArgoCD on both clusters (GitOps)

**Files:**
- Create: `deploy/argocd/bootstrap/install.yaml`
- Create: `deploy/argocd/apps/voxora-backend.yaml`
- Create: `deploy/argocd/apps/voxora-frontend.yaml`

- [ ] **Step 1: Install ArgoCD on both clusters**

```bash
for ctx in gke_voxora-staging-gcp_asia-south1_voxora-staging arn:aws:eks:ap-south-1:ACCOUNT:cluster/voxora-staging; do
  kubectl --context $ctx create namespace argocd || true
  kubectl --context $ctx apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v2.13.0/manifests/install.yaml
done
```

- [ ] **Step 2: Define Application CRDs (one per service per cluster)**

`deploy/argocd/apps/voxora-backend.yaml`:
```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: voxora-backend-gcp
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/voxora/voxora.git
    targetRevision: main
    path: deploy/k8s-manifests/voxora-backend/overlays/gcp
  destination:
    server: https://kubernetes.default.svc
    namespace: voxora
  syncPolicy:
    automated: { prune: true, selfHeal: true }
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: voxora-backend-aws
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/voxora/voxora.git
    targetRevision: main
    path: deploy/k8s-manifests/voxora-backend/overlays/aws
  destination:
    server: https://kubernetes.default.svc
    namespace: voxora
  syncPolicy:
    automated: { prune: true, selfHeal: true }
```

- [ ] **Step 3: Apply + commit**

```bash
kubectl apply -f deploy/argocd/apps/ --context gke_voxora-staging-gcp_asia-south1_voxora-staging
kubectl apply -f deploy/argocd/apps/ --context arn:aws:eks:ap-south-1:ACCOUNT:cluster/voxora-staging
git add deploy/argocd/
git commit -m "feat(infra): ArgoCD on both clusters with voxora-backend / -frontend Applications"
```

---

## Task 10: Observability stack — Tempo+Loki+Mimir+Grafana+OTel Collector on both clusters

**Files:**
- Create: `deploy/helm-values/observability/tempo-values.yaml`
- Create: `deploy/helm-values/observability/loki-values.yaml`
- Create: `deploy/helm-values/observability/mimir-values.yaml`
- Create: `deploy/helm-values/observability/grafana-values.yaml`
- Create: `deploy/helm-values/observability/otel-collector-values.yaml`
- Create: `deploy/argocd/apps/observability.yaml`

- [ ] **Step 1: Helm values**

`deploy/helm-values/observability/tempo-values.yaml`:
```yaml
storage:
  trace:
    backend: gcs
    gcs:
      bucket_name: voxora-staging-tempo
ingester:
  replicas: 2
querier:
  replicas: 2
```

`deploy/helm-values/observability/loki-values.yaml`:
```yaml
loki:
  schemaConfig:
    configs:
      - from: "2026-05-23"
        store: tsdb
        object_store: gcs
        schema: v13
        index: { prefix: loki_index_, period: 24h }
  storage:
    type: gcs
    bucketNames:
      chunks: voxora-staging-loki-chunks
      ruler: voxora-staging-loki-ruler
```

`deploy/helm-values/observability/mimir-values.yaml`:
```yaml
mimir:
  structuredConfig:
    common:
      storage:
        backend: gcs
        gcs: { bucket_name: voxora-staging-mimir }
```

`deploy/helm-values/observability/grafana-values.yaml`:
```yaml
adminUser: admin
adminPassword: ""   # populated from ExternalSecret
datasources:
  datasources.yaml:
    apiVersion: 1
    datasources:
      - name: Tempo-GCP
        type: tempo
        url: http://tempo.observability.svc.cluster.local:3200
      - name: Tempo-AWS
        type: tempo
        url: http://tempo.observability.svc.cluster.local:3200   # via cross-cluster service
      - name: Loki-GCP
        type: loki
        url: http://loki.observability.svc.cluster.local:3100
      - name: Mimir-GCP
        type: prometheus
        url: http://mimir-query-frontend.observability.svc.cluster.local:8080/prometheus
```

`deploy/helm-values/observability/otel-collector-values.yaml`:
```yaml
mode: daemonset
config:
  receivers:
    otlp:
      protocols:
        grpc: { endpoint: "0.0.0.0:4317" }
        http: { endpoint: "0.0.0.0:4318" }
  processors:
    batch: {}
  exporters:
    otlp/tempo:
      endpoint: tempo.observability.svc.cluster.local:4317
      tls: { insecure: true }
    loki:
      endpoint: http://loki.observability.svc.cluster.local:3100/loki/api/v1/push
    prometheusremotewrite:
      endpoint: http://mimir-distributor.observability.svc.cluster.local:8080/api/v1/push
  service:
    pipelines:
      traces:  { receivers: [otlp], processors: [batch], exporters: [otlp/tempo] }
      logs:    { receivers: [otlp], processors: [batch], exporters: [loki] }
      metrics: { receivers: [otlp], processors: [batch], exporters: [prometheusremotewrite] }
```

- [ ] **Step 2: Wrap in an ArgoCD Application**

`deploy/argocd/apps/observability.yaml`:
```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: observability
  namespace: argocd
spec:
  generators:
    - clusters: {}
  template:
    metadata:
      name: 'observability-{{name}}'
    spec:
      project: default
      source:
        repoURL: https://github.com/voxora/voxora.git
        targetRevision: main
        path: deploy/helm-values/observability
      destination:
        server: '{{server}}'
        namespace: observability
      syncPolicy:
        automated: { prune: true, selfHeal: true }
        syncOptions: [CreateNamespace=true]
```

- [ ] **Step 3: Apply + verify**

```bash
kubectl apply -f deploy/argocd/apps/observability.yaml --context <gke-ctx>
# After sync:
kubectl --context <gke-ctx> -n observability port-forward svc/grafana 3000:80
# Open localhost:3000, verify datasources reachable, run a trace lookup
```

- [ ] **Step 4: Commit**

```bash
git add deploy/
git commit -m "feat(infra): self-hosted Tempo+Loki+Mimir+Grafana+OTel Collector on both clusters"
```

---

## Task 11: Sentry (managed) + Blackbox synthetic monitors

**Files:**
- Create: `deploy/k8s-manifests/observability/blackbox-monitor.yaml`

- [ ] **Step 1: Provision Sentry project (UI step)**

Create a Sentry org + project "voxora-backend". Copy the DSN into Secret Manager as `voxora-sentry-dsn`.

- [ ] **Step 2: Blackbox synthetic monitor**

`deploy/k8s-manifests/observability/blackbox-monitor.yaml`:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata: { name: blackbox-exporter, namespace: observability }
spec:
  replicas: 1
  selector: { matchLabels: { app: blackbox-exporter } }
  template:
    metadata: { labels: { app: blackbox-exporter } }
    spec:
      containers:
        - name: blackbox
          image: prom/blackbox-exporter:v0.25.0
          ports: [{ containerPort: 9115 }]
---
apiVersion: monitoring.coreos.com/v1
kind: Probe
metadata: { name: voxora-healthz, namespace: observability }
spec:
  jobName: voxora-healthz
  prober: { url: blackbox-exporter.observability.svc.cluster.local:9115 }
  module: http_2xx
  targets:
    staticConfig:
      static:
        - https://api-gcp.voxora.dev/healthz
        - https://api-aws.voxora.dev/healthz
  interval: 30s
```

- [ ] **Step 3: Commit**

```bash
git add deploy/k8s-manifests/observability/
git commit -m "feat(infra): Blackbox synthetic monitors hitting healthz from both clusters"
```

---

## Task 12: Cloudflare DNS + WAF in front of both clusters

**Files:**
- Create: `infra/modules/cloudflare_dns_waf/main.tf`
- Create: `infra/envs/staging/shared/main.tf`

- [ ] **Step 1: Cloudflare module**

`infra/modules/cloudflare_dns_waf/main.tf`:
```hcl
variable "zone_id" { type = string }
variable "gcp_ingress_ip" { type = string }
variable "aws_ingress_lb" { type = string }   # ALB DNS name
variable "allowed_office_ips" { type = list(string), default = [] }

resource "cloudflare_record" "api_gcp" {
  zone_id = var.zone_id
  name    = "api-gcp"
  type    = "A"
  value   = var.gcp_ingress_ip
  proxied = true
}

resource "cloudflare_record" "api_aws" {
  zone_id = var.zone_id
  name    = "api-aws"
  type    = "CNAME"
  value   = var.aws_ingress_lb
  proxied = true
}

resource "cloudflare_record" "api_weighted" {
  zone_id = var.zone_id
  name    = "api"
  type    = "A"
  value   = var.gcp_ingress_ip
  proxied = true
  comment = "Primary; Cloudflare Load Balancer weighted policy added in shared/main.tf"
}

resource "cloudflare_ruleset" "ip_allowlist" {
  zone_id = var.zone_id
  name    = "voxora-phase0-ip-allowlist"
  kind    = "zone"
  phase   = "http_request_firewall_custom"
  rules {
    action      = "block"
    expression  = "not ip.src in {${join(" ", formatlist("%s", var.allowed_office_ips))}}"
    description = "Phase 0: internal-only ingress"
    enabled     = true
  }
}
```

- [ ] **Step 2: Wire shared**

`infra/envs/staging/shared/main.tf`:
```hcl
provider "cloudflare" {}

module "dns" {
  source              = "../../../modules/cloudflare_dns_waf"
  zone_id             = var.cloudflare_zone_id
  gcp_ingress_ip      = data.terraform_remote_state.gcp.outputs.ingress_ip
  aws_ingress_lb      = data.terraform_remote_state.aws.outputs.ingress_lb_dns
  allowed_office_ips  = ["1.2.3.4/32"]   # replace with real office CIDRs
}
```

- [ ] **Step 3: Apply + commit**

```bash
cd infra/envs/staging/shared && terraform apply -auto-approve
git add infra/
git commit -m "feat(infra): Cloudflare DNS + WAF with Phase 0 IP allowlist"
```

---

## Task 13: CI — Terraform plan + apply pipelines

**Files:**
- Create: `.github/workflows/terraform-plan.yml`
- Create: `.github/workflows/terraform-apply.yml`

- [ ] **Step 1: Plan-on-PR pipeline**

`.github/workflows/terraform-plan.yml`:
```yaml
name: terraform-plan
on:
  pull_request:
    paths: ['infra/**']

jobs:
  plan:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        env: [staging/gcp, staging/aws, staging/shared]
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.10.0 }
      - name: Auth (GCP)
        if: contains(matrix.env, 'gcp')
        uses: google-github-actions/auth@v2
        with: { workload_identity_provider: ${{ secrets.GCP_WIF_PROVIDER }}, service_account: ${{ secrets.GCP_SA }} }
      - name: Auth (AWS)
        if: contains(matrix.env, 'aws')
        uses: aws-actions/configure-aws-credentials@v4
        with: { role-to-assume: ${{ secrets.AWS_OIDC_ROLE }}, aws-region: ap-south-1 }
      - run: terraform -chdir=infra/envs/${{ matrix.env }} init -input=false
      - run: terraform -chdir=infra/envs/${{ matrix.env }} plan -no-color
```

- [ ] **Step 2: Apply-on-merge pipeline**

`.github/workflows/terraform-apply.yml`:
```yaml
name: terraform-apply
on:
  push:
    branches: [main]
    paths: ['infra/**']

jobs:
  apply:
    runs-on: ubuntu-latest
    environment: staging
    strategy:
      matrix:
        env: [staging/gcp, staging/aws, staging/shared]
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.10.0 }
      # auth steps identical to plan
      - run: terraform -chdir=infra/envs/${{ matrix.env }} init -input=false
      - run: terraform -chdir=infra/envs/${{ matrix.env }} apply -auto-approve -input=false
```

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/
git commit -m "ci: Terraform plan-on-PR + apply-on-merge for all staging envs"
```

---

## Task 14: CI — Build, sign (cosign), push images to AR + ECR

**Files:**
- Create: `.github/workflows/build-and-push.yml`

- [ ] **Step 1: Workflow**

`.github/workflows/build-and-push.yml`:
```yaml
name: build-and-push
on:
  push:
    branches: [main]
    paths: ['backend/**', 'frontend/**']

permissions:
  id-token: write   # cosign keyless + cloud OIDC
  contents: read

jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: google-github-actions/auth@v2
        with: { workload_identity_provider: ${{ secrets.GCP_WIF_PROVIDER }}, service_account: ${{ secrets.GCP_SA }} }
      - uses: aws-actions/configure-aws-credentials@v4
        with: { role-to-assume: ${{ secrets.AWS_OIDC_ROLE }}, aws-region: ap-south-1 }
      - run: |
          gcloud auth configure-docker asia-south1-docker.pkg.dev
          aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin ${{ secrets.AWS_ACCOUNT }}.dkr.ecr.ap-south-1.amazonaws.com
      - uses: docker/build-push-action@v6
        with:
          context: backend
          push: true
          tags: |
            asia-south1-docker.pkg.dev/voxora-staging-gcp/voxora/backend:${{ github.sha }}
            ${{ secrets.AWS_ACCOUNT }}.dkr.ecr.ap-south-1.amazonaws.com/voxora/backend:${{ github.sha }}
      - uses: sigstore/cosign-installer@v3
      - run: |
          cosign sign --yes asia-south1-docker.pkg.dev/voxora-staging-gcp/voxora/backend:${{ github.sha }}
          cosign sign --yes ${{ secrets.AWS_ACCOUNT }}.dkr.ecr.ap-south-1.amazonaws.com/voxora/backend:${{ github.sha }}

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # mirrors backend with context: frontend, image: frontend
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/build-and-push.yml
git commit -m "ci: build + sign (cosign) + push container images to AR and ECR"
```

---

## Task 15: Backend k8s manifests + ArgoCD overlay per cluster

**Files:**
- Create: `deploy/k8s-manifests/voxora-backend/base/{deployment.yaml, service.yaml, ingress.yaml, hpa.yaml, kustomization.yaml}`
- Create: `deploy/k8s-manifests/voxora-backend/overlays/gcp/kustomization.yaml`
- Create: `deploy/k8s-manifests/voxora-backend/overlays/aws/kustomization.yaml`

- [ ] **Step 1: Base manifests**

`deploy/k8s-manifests/voxora-backend/base/deployment.yaml`:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata: { name: voxora-backend, namespace: voxora }
spec:
  replicas: 2
  selector: { matchLabels: { app: voxora-backend } }
  template:
    metadata:
      labels: { app: voxora-backend }
      annotations: { sidecar.opentelemetry.io/inject: "false" }
    spec:
      serviceAccountName: voxora-backend
      containers:
        - name: backend
          image: PLACEHOLDER_IMAGE   # overlay patches per cluster + commit-sha
          ports: [{ containerPort: 8000 }]
          envFrom:
            - secretRef: { name: voxora-backend-secrets }
          env:
            - { name: VOXORA_OTLP_ENDPOINT, value: "http://otel-collector.observability.svc.cluster.local:4317" }
            - { name: VOXORA_ENVIRONMENT, value: "staging" }
          readinessProbe: { httpGet: { path: /readyz, port: 8000 }, initialDelaySeconds: 5, periodSeconds: 5 }
          livenessProbe:  { httpGet: { path: /healthz, port: 8000 }, initialDelaySeconds: 10, periodSeconds: 10 }
          resources:
            requests: { cpu: 100m, memory: 256Mi }
            limits:   { cpu: 1000m, memory: 1Gi }
```

`deploy/k8s-manifests/voxora-backend/base/service.yaml`:
```yaml
apiVersion: v1
kind: Service
metadata: { name: voxora-backend, namespace: voxora }
spec:
  selector: { app: voxora-backend }
  ports: [{ port: 80, targetPort: 8000 }]
```

`deploy/k8s-manifests/voxora-backend/base/ingress.yaml`:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata: { name: voxora-backend, namespace: voxora }
spec:
  rules:
    - host: PLACEHOLDER_HOST   # overlay patches
      http:
        paths:
          - path: /
            pathType: Prefix
            backend: { service: { name: voxora-backend, port: { number: 80 } } }
```

`deploy/k8s-manifests/voxora-backend/base/hpa.yaml`:
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: { name: voxora-backend, namespace: voxora }
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: voxora-backend }
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource: { name: cpu, target: { type: Utilization, averageUtilization: 70 } }
```

`deploy/k8s-manifests/voxora-backend/base/kustomization.yaml`:
```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: [deployment.yaml, service.yaml, ingress.yaml, hpa.yaml]
```

- [ ] **Step 2: Overlay (GCP)**

`deploy/k8s-manifests/voxora-backend/overlays/gcp/kustomization.yaml`:
```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: voxora
resources: [../../base]
patches:
  - target: { kind: Deployment, name: voxora-backend }
    patch: |-
      - op: replace
        path: /spec/template/spec/containers/0/image
        value: asia-south1-docker.pkg.dev/voxora-staging-gcp/voxora/backend:GITSHA
  - target: { kind: Ingress, name: voxora-backend }
    patch: |-
      - op: replace
        path: /spec/rules/0/host
        value: api-gcp.voxora.dev
```

- [ ] **Step 3: Overlay (AWS)** mirrors with ECR image + `api-aws.voxora.dev` host.

- [ ] **Step 4: Commit**

```bash
git add deploy/k8s-manifests/voxora-backend/
git commit -m "feat(infra): backend k8s manifests + per-cluster Kustomize overlays"
```

---

## Task 16: Frontend k8s manifests (mirror of Task 15 with image: frontend, port 3000)

**Files:**
- Create: `deploy/k8s-manifests/voxora-frontend/{base, overlays/gcp, overlays/aws}/...`

- [ ] **Step 1: Same shape as Task 15 with `image: voxora/frontend`, `containerPort: 3000`, no DB secret refs (frontend doesn't talk to DB).**

- [ ] **Step 2: Commit**

```bash
git add deploy/k8s-manifests/voxora-frontend/
git commit -m "feat(infra): frontend k8s manifests + per-cluster overlays"
```

---

## Task 17: ArgoCD image-updater for commit-sha bumping

**Files:**
- Create: `deploy/argocd/apps/argocd-image-updater.yaml`
- Modify: `deploy/k8s-manifests/voxora-backend/overlays/{gcp,aws}/kustomization.yaml` (annotations)

- [ ] **Step 1: Install image-updater**

```bash
for ctx in <gke-ctx> <eks-ctx>; do
  helm upgrade --install argocd-image-updater argo/argocd-image-updater -n argocd --kube-context $ctx
done
```

- [ ] **Step 2: Annotate Applications to track latest commit-sha tag matching `^[a-f0-9]{40}$`**

Add to `deploy/argocd/apps/voxora-backend.yaml`:
```yaml
metadata:
  annotations:
    argocd-image-updater.argoproj.io/image-list: backend=asia-south1-docker.pkg.dev/voxora-staging-gcp/voxora/backend
    argocd-image-updater.argoproj.io/backend.update-strategy: latest
    argocd-image-updater.argoproj.io/backend.allow-tags: "regexp:^[a-f0-9]{40}$"
```

- [ ] **Step 3: Commit**

```bash
git add deploy/
git commit -m "feat(infra): ArgoCD image-updater auto-tracking commit-sha image tags"
```

---

## Task 18: Security baseline — tflint, tfsec, checkov, trivy, gitleaks, cosign-verify policy

**Files:**
- Create: `.github/workflows/security-scan.yml`
- Create: `deploy/argocd/apps/policy-controller.yaml`

- [ ] **Step 1: CI workflow**

`.github/workflows/security-scan.yml`:
```yaml
name: security-scan
on:
  pull_request:
  push: { branches: [main] }

jobs:
  terraform:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: terraform-linters/setup-tflint@v4
      - run: tflint --recursive --chdir infra
      - uses: aquasecurity/tfsec-action@v1
        with: { working_directory: infra }
      - uses: bridgecrewio/checkov-action@v12
        with: { directory: infra }
  containers:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aquasecurity/trivy-action@0.28.0
        with:
          scan-type: fs
          scan-ref: .
          severity: CRITICAL,HIGH
      - uses: gitleaks/gitleaks-action@v2
```

- [ ] **Step 2: cosign verify admission policy**

Install Sigstore Policy Controller via Helm on both clusters and add a `ClusterImagePolicy` requiring cosign signatures on the AR/ECR image prefixes.

`deploy/argocd/apps/policy-controller.yaml`:
```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata: { name: policy-controller, namespace: argocd }
spec:
  generators: [{ clusters: {} }]
  template:
    metadata: { name: 'policy-controller-{{name}}' }
    spec:
      project: default
      source:
        repoURL: https://github.com/sigstore/helm-charts.git
        path: charts/policy-controller
        targetRevision: HEAD
      destination: { server: '{{server}}', namespace: cosign-system }
      syncPolicy:
        automated: { prune: true, selfHeal: true }
        syncOptions: [CreateNamespace=true]
```

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/security-scan.yml deploy/argocd/apps/policy-controller.yaml
git commit -m "ci: tflint/tfsec/checkov/trivy/gitleaks + cosign-verify admission"
```

---

## Task 19: Runbooks (DB failover, cluster failover, cert rotation, secret rotation)

**Files:**
- Create: `runbooks/db-failover.md`
- Create: `runbooks/cluster-failover.md`
- Create: `runbooks/cert-rotation.md`
- Create: `runbooks/secret-rotation.md`

- [ ] **Step 1: DB failover runbook**

`runbooks/db-failover.md`:
```markdown
# DB Failover Runbook (Cloud SQL → RDS)

## Trigger
SEV-1: Cloud SQL primary unavailable for > 5 minutes, or planned failover drill.

## Pre-checks
1. `kubectl --context <gke> -n observability port-forward svc/grafana 3000` → confirm replication lag < 60 s.
2. `psql <rds-endpoint>` → `SELECT pg_is_in_recovery();` should return `t`.

## Execute (planned)
1. Quiesce writes on Cloud SQL primary:
   ```
   gcloud sql instances patch voxora-staging-pg-primary --availability-type=ZONAL --activation-policy=NEVER
   ```
2. Wait until pglogical replication lag = 0:
   ```
   SELECT * FROM pglogical.show_subscription_status;
   ```
3. Promote RDS standby:
   ```sql
   -- on RDS:
   SELECT pglogical.drop_subscription('voxora_sub_from_gcp');
   ALTER SYSTEM SET default_transaction_read_only = off;
   SELECT pg_reload_conf();
   ```
4. Rotate `VOXORA_DATABASE_URL` in GCP Secret Manager to the RDS endpoint.
5. ExternalSecret refresh kicks in within `refreshInterval` (default 1 h) — force refresh:
   ```
   kubectl --context <ctx> -n voxora annotate externalsecret voxora-backend-secrets force-sync=$(date +%s) --overwrite
   ```
6. Restart backend pods on both clusters:
   ```
   for ctx in <gke> <eks>; do kubectl --context $ctx -n voxora rollout restart deploy/voxora-backend; done
   ```
7. Trigger a fresh outbound call from the admin UI. Verify it completes end-to-end.

## Rollback
Reverse with `VOXORA_DATABASE_URL` → Cloud SQL endpoint, then re-establish reverse pglogical subscription (Cloud SQL → RDS becomes RDS → Cloud SQL temporarily).

## Phase 0 done-gate
Execute this runbook once, in front of the team. Document the timing.
```

- [ ] **Step 2: Cluster failover, cert rotation, secret rotation**

Mirror the structure: trigger, pre-checks, execute, rollback. Keep each runbook < 60 lines.

- [ ] **Step 3: Commit**

```bash
git add runbooks/
git commit -m "docs: SEV-1 runbooks for DB failover, cluster failover, cert + secret rotation"
```

---

## Task 20: Execute the failover drill (done-gate #6 from spec §10.2)

This is an **operational task**, not a code change. Output is a written drill report.

- [ ] **Step 1: Schedule a drill window with the team.**
- [ ] **Step 2: Execute `runbooks/db-failover.md` end-to-end.**
- [ ] **Step 3: Capture timing per step + any issues in `runbooks/drills/2026-XX-XX-failover-drill-1.md`.**
- [ ] **Step 4: Commit the drill report.**

```bash
git add runbooks/drills/
git commit -m "ops: complete first cross-cloud Postgres failover drill"
```

---

## Self-Review Checklist

- [ ] **Spec coverage:** spec §7 sub-deliverables → tasks (Terraform layout T1; GKE T2; EKS T3; Cloud SQL T4; RDS standby T5; cross-cloud VPN + replication T6; storage T7; secrets T8; ArgoCD T9; observability T10; Sentry+blackbox T11; Cloudflare T12; CI plan/apply T13; build+sign+push T14; backend manifests T15; frontend manifests T16; image-updater T17; security baseline T18; runbooks T19; failover drill T20). Spec §7.2 exit criteria 1–6 all map.
- [ ] **Placeholder scan:** all `PLACEHOLDER_*` strings live in Kustomize base files explicitly to be patched by overlays — that's by design, called out in task text, not vague TODOs.
- [ ] **Type consistency:** `voxora-staging-pg-primary`, `voxora-staging-pg-standby` names match across modules and runbook; `voxora-backend-secrets` consistent across ExternalSecret + Deployment.
- [ ] **Coverage gap noted:** Mimir/Tempo/Loki use GCS buckets named `voxora-staging-{tempo,loki-chunks,loki-ruler,mimir}` — Task 7's bucket module only creates `voxora-staging-recordings`. **Add a follow-up bullet to Task 7** to create the observability buckets, or move them into Task 10 itself. Implementer note: do this at Task 10 step 0 before applying the observability ApplicationSet.

---

**Plan complete and saved to `docs/superpowers/plans/2026-05-23-phase-0-workstream-a-infra.md`.**
