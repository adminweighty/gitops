# RightProperty365 GitOps

This repository also deploys InvoiceHuru production (API, scheduler and admin); see [invoicehuru/README.md](invoicehuru/README.md). It also deploys the Harare After Hours API; see [harareafterhours/README.md](harareafterhours/README.md).

Argo CD source for RightProperty365. The Argo CD Application `rightproperty-staging` follows `environments/staging` on the `main` branch and syncs by itself. **Production is not deployed**: see "Production" below.

## How an image reaches staging

- The application repositories (`adminweighty/rightproperty365backend`, `adminweighty/rightproperty365-frontend`) build on every push to their `dev` branch and publish `ghcr.io/adminweighty/<repository>:sha-<full commit>`.
- Their workflows then try to put the new tag into `environments/staging/kustomization.yaml` with `scripts/set-image.py`. That step needs a `GITOPS_TOKEN` secret in each application repository. **It is not configured**, so the workflow run ends as failed after the image is published, and the tag is put into `environments/staging/kustomization.yaml` by hand (one commit on `main`).
- Before a commit that brings a new database migration, take a backup on the server: `pg_dump -Fc` from the `postgres` Deployment into `/var/lib/rightproperty/backups/pre-<migration>-<time>.dump`. Nothing in this repository takes backups.
- Migrations run by themselves as an Argo CD PreSync Job (`/app/migrate up`, same image as the API). A failed migration stops the sync and leaves the running API as it was; it does not roll anything back.
- Validate a change with `kubectl kustomize environments/staging`.

## Staging (`environments/staging`, namespace `rightproperty-staging`)

- **API** (2 pods), **worker** (2 pods, `worker.yaml`) and the migration Job all run from the one backend image, which also carries `/app/worker`, `/app/migrate`, `/app/reindex` and `/app/adminctl`. The API and the worker share one environment patch in `kustomization.yaml`.
- **Website** (2 pods). Its readiness and liveness probes call `GET /api/healthz`, which answers while the Next.js server runs and is not affected by the maintenance page. The probes and the resource requests and limits of the website and the API are patches in `environments/staging/kustomization.yaml`, not in `base`, because `base` is shared with production.
- **The staging website shows a maintenance page until 4 January 2027 08:00 Harare time.** That is built into the website image by its publish workflow (`NEXT_PUBLIC_MAINTENANCE_UNTIL`), not set here. The staging API is open.
- **PostgreSQL** (`postgres.yaml`): one pod, data on this VM at `/var/lib/rightproperty/staging-postgres`. Not highly available.
- **Elasticsearch** (`elasticsearch.yaml`): one node for listing search, data at `/var/lib/rightproperty/staging-elasticsearch` (uid 1000), no Ingress. PostgreSQL stays the source of truth: rebuild the index with `kubectl -n rightproperty-staging exec deploy/worker -- /app/reindex`. Not set up: snapshots, TLS inside the cluster.
- **ClamAV** (`clamav.yaml`): one pod, ClusterIP only. The API and the worker scan every upload (`MALWARE_SCANNER=clamav`, `CLAMD_ADDRESS=clamav:3310`). `MALWARE_SCAN_MAX_BYTES` must equal clamd's `StreamMaxLength`. The signatures are downloaded again on every start of the pod.
- **Files** are in a private Amazon S3 bucket (`STORAGE_DRIVER=s3`, `S3_*`). The Secret `aws-s3-credentials` holds `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`; the patch maps them to the `S3_*` names the API reads. **MinIO** (`minio.yaml`) is scaled to zero; its old data is kept at `/var/lib/rightproperty/staging-minio` until someone decides otherwise.
- **Ingress**: Traefik. Host Nginx terminates TLS and forwards to it. `TRUSTED_PROXIES` on the API names the pod network and loopback so the API sees the real client address.
- **Secrets are made by hand on the cluster and are never in this repository**: `api-database`, `postgres-credentials`, `aws-s3-credentials`, `elasticsearch-credentials`, `resend-credentials`, `admin-mfa`, `fcm-credentials`, `minio-credentials`, `seed-credentials`.
- **Monitoring**: the API and the worker serve Prometheus metrics on `:9090` inside the pod. `monitoring/` holds alert rules and a scrape example. **They are not applied: this cluster has no Prometheus.**

## Production (`environments/production`)

- Nothing is deployed. The namespace `rightproperty-production` is empty and the Argo CD Application in `argocd/production.yaml` has not been created on the cluster.
- **Do not create or sync it from `main`.** The production kustomization on `main` is the starter's placeholder: its image names are placeholders, it passes `AWS_*` variables the API does not read, and it has no worker, no MFA key and no backup step.
- The proposed definition is on the branch **`production-readiness`** of this repository (this branch, if you are reading it there): `environments/production/README.md` says what it defines and what must exist before the first sync. It is a proposal to review and merge, not something to apply as it is.

## Other applications in this repository

`invoicehuru/` and `harareafterhours/` are separate applications with their own Argo CD Applications and READMEs.
