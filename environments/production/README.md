# RightProperty365 production: a proposal, not deployed

This directory, on the branch `production-readiness`, is what production would run. Nothing here has been applied:
the namespace `rightproperty-production` is empty and the Argo CD Application does not exist on the cluster. Review
it, change what is wrong for you, merge it to `main`, and only then create the Application.

It was written on 25 December 2026 against backend API 0.83.0 and website commit `faaa87e`.

## What it defines

| Part | File | Notes |
| --- | --- | --- |
| API, 2 pods | `../../base/api.yaml` + patches | Probes on `/readyz` and `/healthz`; requests 200m / 256Mi, limit 1Gi |
| Website, 2 pods | `../../base/frontend.yaml` + patches | Probes on `GET /api/healthz`; requests 200m / 256Mi, limit 1Gi |
| Worker, 2 pods | `worker.yaml` | Same image and environment as the API. Without it no email is sent and nothing expires or renews |
| Backup before every sync | `backup.yaml` | PreSync, wave -1: `pg_dump` to `/var/lib/rightproperty/backups/production` on this VM; 30 days kept |
| Migrations | `migration.yaml` | PreSync, wave 0: `/app/migrate up`, after the backup |
| Ingress | `ingress.yaml` | `rightproperty365.com` to the website, `api.rightproperty365.com` to the API (unchanged) |
| Argo CD Application | `../../argocd/production.yaml` | **Manual sync**: no `automated` block |

The API and the worker get one environment: `APP_ENV=production`, `PUBLIC_WEB_URL`, `CORS_ALLOWED_ORIGINS`,
`TRUSTED_PROXIES`, `METRICS_ADDR`, `MAIL_DRIVER=resend`, `EMAIL_FROM`, `STORAGE_DRIVER=s3` with the `S3_*` names the
API reads, `SEARCH_DRIVER=database`, and references to the Secrets below. No secret value is in this repository.

## What was wrong on `main` and is corrected here

- Storage was passed as `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`. The API reads
  none of those names, and with `APP_ENV=production` and no `STORAGE_DRIVER` it refuses to start. Now
  `STORAGE_DRIVER=s3` and `S3_ENDPOINT`, `S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`.
- No `MFA_ENCRYPTION_KEY`: MFA is required for administrators in production and the API does not start without the
  key. It is now a required Secret reference.
- No worker.
- `WEB_BASE_URL` (the old name) is now `PUBLIC_WEB_URL`. `EMAIL_FROM` and `METRICS_ADDR` are set.
- One replica of each; now two.
- No backup before a migration; now a PreSync Job.
- The Application synced by itself; now it is manual.
- The environment patch targeted the API only; it now targets the API and the worker.

## Before the first sync: what must exist

1. **Images.** `kustomization.yaml` still has the starter's placeholder image names and tags, on purpose. They are
   set when the application repositories' `production` branches are built. The website image must be `faaa87e` or
   later (earlier images have no `/api/healthz`, so their pods never become ready) and must be built for
   production: `NEXT_PUBLIC_API_URL=https://api.rightproperty365.com`, `NEXT_PUBLIC_SITE_URL=https://rightproperty365.com`,
   no maintenance time. The website's publish workflow already does this on its `production` branch.
2. **Secrets in the namespace `rightproperty-production`**, made by hand, never committed:

   | Secret | Keys | Notes |
   | --- | --- | --- |
   | `api-database` | `DATABASE_URL`; optional `DATABASE_DIRECT_URL` | The production PostgreSQL. `DATABASE_DIRECT_URL` only if `DATABASE_URL` goes through a transaction pooler |
   | `admin-mfa` | `MFA_ENCRYPTION_KEY` | 32 random bytes, base64 (`openssl rand -base64 32`). A new key for production, not the staging key. Losing it locks every administrator out of MFA |
   | `aws-s3-credentials` | `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | A production bucket and a key limited to it. Check `S3_ENDPOINT` in `kustomization.yaml` matches the region. The bucket needs a CORS rule that lets `https://rightproperty365.com` PUT (browser uploads) |
   | `resend-credentials` | `RESEND_API_KEY` | The sender domain of `EMAIL_FROM` must be verified in Resend |

3. **The database** exists, is reachable from the cluster, and is PostgreSQL 16 or 17 (the backup image is 17).
4. **The backup directory** on this VM: `/var/lib/rightproperty/backups/production`, writable by uid 999. The backup
   Job fails, and the sync stops, if it is missing.
5. **TLS and DNS** for `rightproperty365.com` and `api.rightproperty365.com` in host Nginx, forwarding to Traefik.
6. **GHCR pull access** for the production images from this cluster.
7. **A first administrator**, after the first sync: `kubectl -n rightproperty-production exec -it deploy/api -- /app/adminctl ...`
   (see the backend handover guide). There is no sample data and no demo sign-in code in production.

## Decisions to confirm

- **Search: `SEARCH_DRIVER=database`.** Production has no Elasticsearch defined, so listing search runs on PostgreSQL.
  It needs nothing else to run, back up or secure. To use Elasticsearch instead, copy `environments/staging/elasticsearch.yaml`,
  give it real storage, snapshots and TLS, add `ELASTICSEARCH_URL` and `ELASTICSEARCH_API_KEY`, and set
  `SEARCH_DRIVER=elasticsearch`.
- **`TRUSTED_PROXIES`** is copied from staging because production would run on the same cluster and ingress. If it
  gets its own ingress or a load balancer in front, change it, or every client looks like the proxy.
- **Sizes** (requests and limits) are starting values, not measured under load. No load test has been run.

## Not included (each is a decision or an account that does not exist yet)

- Malware scanning: staging runs ClamAV (`environments/staging/clamav.yaml`); production here has
  `MALWARE_SCANNER` unset, so **uploads would not be scanned**. Copy `clamav.yaml` and the three `MALWARE_*` /
  `CLAMD_ADDRESS` variables from staging to turn it on.
- Push notifications (`FCM_*`), the Resend delivery webhook (`RESEND_WEBHOOK_SECRET`), online payment
  (`PAYMENT_GATEWAY`): off. Each needs keys from an account that has not been provided.
- `LISTING_PACKAGE_REQUIRED` (staging has `true`): unset here, so an organisation with no package can still publish.
  A pricing decision.
- Monitoring: the cluster has no Prometheus, so nothing scrapes `METRICS_ADDR` and the alert rules in `monitoring/`
  are not applied.
- Copying backups off this machine, and a restore drill.
- Autoscaling: replicas are fixed.

## Checking it

`kubectl kustomize environments/production` must render. Rendering changes nothing on the cluster.
