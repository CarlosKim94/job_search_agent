# Hosting options and decision constraints

**Research checked:** 2026-11-17. Prices and platform limits can change; this is a dated comparison, not a quote.

## Owner constraints and result

The owner set a **€0 monthly ceiling**, **€0 one-time ceiling**, and made **EU/EEA residency mandatory** (decision recorded on [issue #23](https://github.com/CarlosKim94/job_search_agent/issues/23#issuecomment-6942910674)). Under those constraints, **none of the three deployment shapes below is presently demonstrated to meet every requirement for the full application**. The free-tier candidates either have material durability, availability, regional control, or unexpected-charge limits. The more controlled, durable configurations have nonzero recurring charges. Do not infer approval to relax the budget or residency requirement from this comparison.

The app stores profile and job-search data in PostgreSQL. For this comparison, “EU/EEA residency” means the app, database, backups, logs, telemetry and support-access paths that can contain personal data must be contractually kept in the EU/EEA. A region picker alone does not prove that condition; verify the provider's DPA, subprocessors, backup location, support access, and data transfer terms before choosing. Global CDNs, analytics and external AI/source providers need separate review. This document does not assert legal compliance.

Prices below are listed in USD where the provider publishes USD. Taxes/VAT, FX conversion and payment-provider fees are excluded; these can make a nominal $0 or USD amount differ from the owner's euro budget. None of the estimates includes OpenAI/model charges, domain registration, a payment card/bank costs, or engineering labour. Those are separate and can be nonzero. A €0 one-time cap also leaves no budget for a paid migration, domain, or setup service.

## Workloads used for cost comparison

- **Demo month:** one developer-led demo, 5 days × 2 hours = 10 active hours; one API instance and one PostgreSQL 18 instance; 1 GB database; 5 GB outbound app traffic; synthetic/test data. The app and DB may be stopped between demo windows only where the provider preserves the volume and does not charge for it.
- **High-usage month:** 730 hours; one continuously available frontend/API deployment (API budget: 0.5 vCPU and 1 GB RAM), PostgreSQL 18 (1 vCPU, 2 GB RAM, 20 GB storage), 100 GB outbound traffic, paid backups. This is a sizing scenario, not a forecast; it excludes replicas, load balancer/CDN, logs, NAT, monitoring, domains, and model usage unless itemized. These exclusions mean actual bills may be higher.
- **Currency basis:** no EUR conversion is stated because provider exchange rates and billing currency depend on account/payment setup. Any positive USD amount is plainly incompatible with a strict €0 cap.

## Deployment shapes

| Shape | EU/EEA and PostgreSQL 18 evidence | Security, backups, scaling and sleep | Cost and fit against owner constraints |
|---|---|---|---|
| **A. Render: Docker frontend + FastAPI + managed Render Postgres in Frankfurt** | Render lists Frankfurt, Germany for services/datastores and supports Postgres 18. The static-site option uses a global CDN, so use a regional Docker web service if residency is required. Region selection does not by itself establish residency for control-plane/support data. | TLS is provided for web services; environment variables and secret files are encrypted at rest. Put DB on Render's private network, restrict inbound DB IPs, and keep credentials/API keys in the dashboard secret store. Paid Postgres has PITR (3 days on Hobby / 7 days on Pro) and logical export. Free web services sleep after inactivity; free DBs expire after 30 days and have no provider recovery. Paid compute can scale vertically; database storage can autoscale upward, not shrink. | **Demo:** nominal $0 for free web and free DB, but free DB lasts only 30 days, is capped at 1 GB and lacks provider backup/recovery; free web is 512 MB and 750 instance-hours/workspace/month, and can sleep/restart. Free egress over the included amount is billed, so $0 is not a guaranteed bill ceiling. **High:** API $25 + DB $40 + 19 GB extra storage × $0.30 = **$70.70/month** before web container ($7 if continuously on), bandwidth/overages, logs or tax; use a 1 CPU/2 GB DB that includes 1 GB storage. With a paid web service total starts at **$77.70/month**. No solution to zero-budget continuity. |
| **B. Railway: three containers (frontend, API, self-managed `postgres:18`) in EU West/Amsterdam** | Railway lists EU West Metal in Amsterdam, Netherlands. PostgreSQL 18 is available as the upstream Docker image, but Railway is hosting a container/volume, not managing a PostgreSQL engine/version for this shape. Keep every service and volume in the same selected region and verify contractual handling of backups/logs/support. | Use private networking for API-to-DB and platform variables for secrets. Railway documents encryption at rest for volumes/backups/environment variables and encrypted private networking. Because Postgres is self-managed, the operator owns patching, backup scheduling, restore drills, upgrades, monitoring and DB availability. Railway serverless/sleep may stop idle app services; do not sleep the DB unless the persistence and wake behavior are explicitly proven. Usage limits can stop workloads, but do not prevent accrued charges. | **Demo:** Free plan offers $1 of monthly usage credit and service limits including 0.5 GB RAM and 0.5 GB volume per service; the service can incur usage beyond credit, and these limits do not establish a reliable, persistent DB arrangement for this app. Set explicit usage limits and stop services between demos; volume retention/deletion is plan-dependent. **High:** illustrative continuous usage at published rates: frontend (0.25 vCPU + 0.5 GB RAM) $10; API (0.5 vCPU + 1 GB) $20; DB (0.25 vCPU + 1 GB) $15; 20 GB volume $3; 100 GB egress $5 = **$53/month usage**. Hobby's $5 subscription includes $5 of usage, so the total remains $53, before backups, monitoring, tax or any overage. Not a zero-cost compliant deployment. |
| **C. AWS: ECS/Fargate in EU (Ireland) + RDS for PostgreSQL 18 in the same region; regional frontend** | AWS lists eu-west-1 as Europe (Ireland) and supports all RDS PostgreSQL 18 versions there. Serve the frontend from an EU-region endpoint rather than a global CDN. Verify current regional engine availability at provisioning time and AWS DPA/subprocessor and support-access conditions. | Keep RDS private in a VPC security group; ECS task role and Secrets Manager for credentials; TLS to RDS; encryption at rest for RDS and backups. RDS automated backups/PITR are configurable. ECS desired count/autoscaling offers explicit scaling; tasks can be scaled to zero for demos, while RDS stop/start limits and storage/backups continue to matter. Rollouts can use a prior task definition/image, but DB schema rollback needs a separate recovery plan. | **Demo:** approximate 10-hour Fargate API+frontend compute is **$0.37** at the published Linux/x86 US example rates (0.5 vCPU/1 GB API plus 0.25 vCPU/0.5 GB frontend); one IPv4 for 10 hours is **$0.05**. Add RDS hours/storage and regional frontend endpoint/load balancer, logs and transfer. Eligible new AWS accounts may get limited RDS Free Tier, but it is time/class/account constrained and not a durable €0 guarantee; there is no assumed free account credit here. **High:** Fargate API at 0.5 vCPU/1 GB × 730 h is about **$18.02**, and regional frontend at 0.25 vCPU/0.5 GB × 730 h is **$9.01**, using the published Linux/x86 US example rates ($0.04048/vCPU-h + $0.004445/GB-h); recalculate eu-west-1 rates. One public IPv4 held 730 h is **$3.65** at AWS's published $0.005/hour. The **$30.68** known subtotal excludes RDS instance-hours, 20 GB database storage, backup storage, frontend endpoint/load balancer, logs and network/NAT; those are variable and nonzero for a durable always-on setup. Use AWS calculator for the full amount. This floor already exceeds €0. |

### Cost notes and uncertainty

- Render's pricing page publishes service and Postgres plan rates. Its free allowance is not an invoice cap: overage egress can be billed. Workspace payment settings and any automatic upgrade behavior must be checked before a live trial.
- Railway's $0 Free tier is a credit/limit plan; resource metering and potential overage remain. A paid Hobby account costs $5/month even when usage is below the included $5. A hard usage limit can stop an app unexpectedly and does not undo already accrued usage.
- AWS RDS's advertised Free Tier applies only to eligible new accounts and covered resources for a limited time. The high-usage AWS amount intentionally shows a reproducible partial cost floor, not a false all-in estimate. Use AWS Pricing Calculator for an exact estimate after region, instance class, storage, backup retention, frontend, logs, and networking are fixed. Avoid NAT gateways/public database IPs; an in-use public IPv4 is currently $0.005/hour.
- Provider rates are USD list prices. VAT, FX, card fees, account-specific credits, discounts, changes in billing policy, taxes, support, and quotas are not assumed. No payment method was added or checked. Require billing alerts/limits and verify whether a card is required before any future account action.

## Topology and configuration mapping

```text
Browser ── HTTPS ──> regional frontend ── HTTPS/API ──> FastAPI
                                                      │ private TLS
                                                      v
                                              PostgreSQL 18
```

The Compose names are useful as logical deployment settings; use each host's secret/config store, never a checked-in `.env` or image build argument for secret values:

| Setting | Purpose / handling |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER` | Database and least-privilege application role. |
| `POSTGRES_PASSWORD` | Secret-store value; rotate after any exposure. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Private managed DB endpoint/port. Enforce TLS if the provider endpoint supports it. |
| `API_HOST`, `API_PORT` | Bind to the platform-provided container interface/port. |
| `CORS_ORIGINS` | Exact deployed browser origin(s), never `*` with credentials. |
| `VITE_API_BASE_URL` | Public HTTPS API URL compiled into the browser bundle; contains no secret. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Optional runtime secret/config only if model features are enabled. Model charges and model-provider processing/residency are outside this hosting comparison and need separate approval. |

Run the existing migration command as a one-off/pre-deploy step before API rollout. The current readiness check already requires PostgreSQL and the current Alembic head. Keep production migrations forward-only and reviewed; do not run `down -v` or an equivalent volume deletion against a hosted DB.

## Security, data, and operations baseline

1. Use EU/EEA region settings for frontend, API, DB, backups, logs and observability; obtain contractual confirmation of data location, subprocessors, support access, and deletion. A service-region dropdown is necessary but not sufficient for the owner's residency rule.
2. Use HTTPS for browser/API and TLS for the database connection. Keep PostgreSQL private; allow ingress only from the application network/security group. Do not publish DB ports to the internet.
3. Put credentials in managed secret storage; scope deployment permissions to the app, DB and secret names. Do not put secrets in build args, logs, support tickets, CI output or the frontend bundle. Rotate DB/API credentials after suspected disclosure.
4. For a paid managed DB, configure backup retention/PITR and test restoring into a separate DB before relying on it. For Railway's self-managed PG container, schedule encrypted off-platform backups in an EU/EEA destination and test restore; this introduces a second provider/storage and cost. A volume alone is not a backup.
5. Collect only operational metrics and redact request bodies, profile data and job text from logs. Set explicit retention and deletion policies. Verify that telemetry and error-reporting providers meet the same residency boundary or disable them.
6. Configure billing alerts at low thresholds and a hard spending cap where available. Free plans can sleep, stop, expire, limit storage/egress, or delete data; they do not promise zero unexpected charges or uninterrupted service.

## Scaling triggers

Review capacity when any trigger persists for 10 minutes or recurs in three demo sessions:

- API CPU above 70%, memory above 75%, or API p95 latency over 1 second.
- PostgreSQL connections above 70% of plan limit, DB CPU above 70%, or query p95 above 500 ms.
- Database storage above 70% or projected growth reaches 80% within 30 days.
- Monthly egress reaches 70% of included allowance, or billing reaches 50% of an approved budget.
- Any missed backup, failed restore test, unhealthy migration, or data residency evidence gap is an immediate stop-and-review trigger, not a scale-up trigger.

Scale API replicas/CPU independently from the database. Increase DB compute/storage only after query/index review; use pooling only when supported and tested. Do not use autoscaling or multiple replicas to bypass the €0 cap without the owner's revised written budget.

## Rollback and recovery outline

1. Keep the previous container image/task revision and frontend build available. If health checks fail after deploy, route traffic back to the prior revision and stop the rollout.
2. Treat schema migrations separately: prefer backward-compatible expand/migrate/contract steps. Do not run destructive downgrade scripts as the application rollback. If data is affected, restore a provider snapshot/PITR copy to a new database, validate it, then change the private connection setting and verify readiness.
3. Preserve the failed database until the restored copy and application are verified. Record the recovery point and expected data loss from the chosen backup cadence. For self-managed PostgreSQL, recovery time and RPO depend on tested backup/restore automation, which is not currently implemented by this repository.
4. After recovery, check health, Alembic revision, sample synthetic read/write, logs for secrets/PII, and billing. Only then remove failed resources after owner review.

## Official sources checked

All pages below are provider-owned documentation, product or pricing pages; checked on **2026-11-17**.

### Render

- [Regions](https://render.com/docs/regions) — Frankfurt region, global-CDN static sites, region changes.
- [Create and connect to Render Postgres](https://render.com/docs/postgresql-creating-connecting), [PostgreSQL 18 availability](https://render.com/changelog/postgresql-18-is-now-available-for-render-postgres-databases), and [Blueprint reference](https://render.com/docs/blueprint-spec) — PG versions, regions and plan definitions.
- [Render pricing](https://render.com/pricing) — compute, DB and storage rates.
- [Free services](https://render.com/docs/free) — sleep, hours, egress, free DB expiration/storage/recovery limits.
- [Postgres recovery and backups](https://render.com/docs/postgresql-backups) — paid PITR and export retention.
- [Environment variables and secrets](https://render.com/docs/configure-environment-variables) and [secret handling](https://render.com/security/how-render-keeps-your-secrets-safe) — secret mechanisms and encryption.

### Railway

- [Regions](https://docs.railway.com/deployments/regions) and [Railway Metal regions/status](https://docs.railway.com/platform/railway-metal) — Amsterdam deployment location/status.
- [Plans and pricing](https://docs.railway.com/pricing/plans), [billing explanation](https://docs.railway.com/pricing/understanding-your-bill), and [cost control](https://docs.railway.com/pricing/cost-control) — free credit, rates, limits, subscription minimum and usage caps.
- [Private networking](https://docs.railway.com/networking/private-networking/how-it-works) and [security](https://docs.railway.com/enterprise/security) — network and encryption properties. These do not replace contractual residency confirmation.
- PostgreSQL is a customer-selected container image for this shape; Railway does not manage that engine's upgrade/backup lifecycle.

### AWS

- [RDS PostgreSQL versions](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-versions.html), [RDS supported regions and engines](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.RDS_Fea_Regions_DB-eng.Feature.MultiAZDBClusters.html), [AWS Regions](https://docs.aws.amazon.com/global-infrastructure/latest/regions/aws-regions.html), and [RDS release calendar](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-release-calendar.html) — PG18 availability and eu-west-1 location.
- [RDS PostgreSQL pricing and Free Tier](https://aws.amazon.com/rds/postgresql/pricing/) — eligible account limits, instance/storage/backup pricing categories and calculator.
- [Fargate pricing](https://aws.amazon.com/fargate/pricing/) and [AWS official Fargate example](https://docs.aws.amazon.com/solutions/latest/prebid-server-deployment-on-aws/cost1.html) — usage dimensions and published example rates used for the partial compute estimate.
- [VPC public IPv4 pricing](https://aws.amazon.com/vpc/pricing/) — $0.005/hour per in-use or idle public IPv4.
- [ECS IAM roles](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs-iam-role-overview.html), [injecting Secrets Manager values](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/specifying-sensitive-data-tutorial.html), [RDS encryption](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html), and [RDS backup/PITR](https://docs.aws.amazon.com/AmazonRDS/latest/gettingstartedguide/managing-backup-restore.html) — access, encryption and recovery controls.

## Decision status

**No provider or deployment shape is selected.** With the current owner constraints, the next decision is whether to keep the app local-only/free-tier experimental, or for the owner to revise a budget and/or residency requirement. A future provider choice must include a current end-to-end quote, written residency evidence, backup/restore plan, card/payment terms, and explicit charge controls. This document does not authorize account creation, payment, provisioning or deployment.
