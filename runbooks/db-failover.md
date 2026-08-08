# Runbook: Database Failover

## Overview

This runbook covers failover procedures for the Voxora Cloud SQL PostgreSQL 16 instance. Cloud SQL provides automated failover for HA instances, but manual intervention may be needed in some scenarios.

---

## Architecture

- **Primary**: `voxora-production-pg` (asia-south1-a)
- **Standby**: Automatic standby in asia-south1-b (HA configuration)
- **Read Replica**: `voxora-production-pg-replica` (asia-south1-c)
- **Connection**: Via Cloud SQL Proxy sidecar in GKE pods

---

## Automated Failover (Cloud SQL HA)

Cloud SQL automatically fails over when:
- Primary instance becomes unresponsive
- Primary zone experiences an outage
- Primary instance is being patched (maintenance window)

**Expected downtime**: 30-120 seconds

### What happens automatically:
1. Cloud SQL detects primary failure
2. Promotes standby to primary
3. Updates DNS/connection routing
4. Applications reconnect via Cloud SQL Proxy

### What to monitor:
```bash
# Check instance status
gcloud sql instances describe voxora-production-pg --format="value(state)"

# Check recent operations
gcloud sql operations list --instance=voxora-production-pg --limit=5
```

---

## Manual Failover Procedure

### When to trigger manual failover:
- Prolonged performance degradation on primary
- Planned maintenance outside auto-maintenance window
- Testing DR procedures

### Steps:

#### 1. Notify the team
```
Post in #voxora-incidents Slack channel:
"🔶 Initiating planned database failover for voxora-production-pg. Expected downtime: ~60s."
```

#### 2. Verify current state
```bash
# Check instance health
gcloud sql instances describe voxora-production-pg \
  --format="table(name,state,region,settings.availabilityType)"

# Check active connections
gcloud sql connect voxora-production-pg --user=voxora --database=voxora << EOF
SELECT count(*) FROM pg_stat_activity WHERE state = 'active';
EOF
```

#### 3. Scale down non-critical workloads (optional)
```bash
# Scale down workers to reduce DB load during failover
kubectl scale deployment worker --replicas=0 -n voxora
```

#### 4. Trigger failover
```bash
gcloud sql instances failover voxora-production-pg --async
```

#### 5. Monitor failover progress
```bash
# Watch instance state
watch -n 5 'gcloud sql instances describe voxora-production-pg --format="value(state)"'

# Check operation status
gcloud sql operations list --instance=voxora-production-pg --limit=1
```

#### 6. Verify application recovery
```bash
# Check backend pods are healthy
kubectl get pods -n voxora -l app.kubernetes.io/component=backend

# Check backend health endpoint
kubectl exec -n voxora deploy/backend -- curl -s http://localhost:8000/health/ready

# Verify database connectivity
kubectl exec -n voxora deploy/backend -- python -c "
from app.core.database import engine
import asyncio
async def check():
    async with engine.connect() as conn:
        result = await conn.execute('SELECT 1')
        print('DB OK:', result.scalar())
asyncio.run(check())
"
```

#### 7. Restore workers
```bash
kubectl scale deployment worker --replicas=3 -n voxora
```

#### 8. Verify read replica
```bash
# Ensure replica is replicating from new primary
gcloud sql instances describe voxora-production-pg-replica \
  --format="value(replicaConfiguration.failoverTarget)"
```

---

## Promote Read Replica to Primary

### When to use:
- Complete regional failure
- Primary and standby both unavailable
- Need to split into independent instances

### ⚠️ WARNING: This is irreversible. The replica becomes an independent instance.

#### Steps:

```bash
# 1. Promote replica
gcloud sql instances promote-replica voxora-production-pg-replica

# 2. Update application config to point to new instance
# Update the CLOUD_SQL_CONNECTION_NAME in the backend secret
kubectl edit secret voxora-backend-secrets -n voxora

# 3. Restart backend pods to pick up new connection
kubectl rollout restart deployment/backend -n voxora
kubectl rollout restart deployment/worker -n voxora

# 4. Verify
kubectl rollout status deployment/backend -n voxora
```

---

## Connection Pool Recovery

If applications show connection errors after failover:

```bash
# Force restart backend pods (resets connection pools)
kubectl rollout restart deployment/backend -n voxora
kubectl rollout restart deployment/worker -n voxora

# Watch for pods to become ready
kubectl rollout status deployment/backend -n voxora --timeout=120s
```

---

## Post-Incident Checklist

- [ ] Verify all services are healthy (`kubectl get pods -n voxora`)
- [ ] Check error rates in Grafana dashboard
- [ ] Verify no data loss (check latest records in key tables)
- [ ] Confirm automated backups are running on new primary
- [ ] Create new read replica if old one was promoted
- [ ] Update incident channel with resolution
- [ ] Schedule post-mortem if unplanned

---

## Contacts

| Role | Contact |
|------|---------|
| Platform Lead | @platform-lead |
| DBA | @database-team |
| On-call SRE | PagerDuty escalation |
| GCP Support | Case via Cloud Console |

---

## Related Runbooks

- [Application Deployment Rollback](./app-rollback.md)
- [Redis Failover](./redis-failover.md)
- [Full Disaster Recovery](./disaster-recovery.md)
