# RightProperty365 GitOps

This repository also deploys InvoiceHuru production (API, scheduler and admin); see [invoicehuru/README.md](invoicehuru/README.md).

Argo CD source for RightProperty365 staging and production. The application repositories publish images to GHCR and update `environments/<environment>/kustomization.yaml` using `scripts/set-image.py`.

- `dev` application branches map to staging; `production` application branches map to production.
- The GitOps repository branch is `main`.
- Staging is initialized to the published frontend and API dev images. Production image mappings remain placeholders until production builds are available; do not sync the production Application until those images and runtime settings have been reviewed.
- The API requires a Kubernetes Secret named `api-database` in each namespace containing `DATABASE_URL`, and requires migrations before use. Do not put credentials in this repository.
- The `aws-s3-credentials` Secret is provisioned separately in each namespace with `AWS_REGION`, `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, and `AWS_SECRET_ACCESS_KEY`. Staging API and worker use these values for S3 storage in `eu-north-1`. Production receives the AWS environment variables but still requires an explicit storage configuration before use.
- Traefik provides ingress. Host Nginx terminates TLS and forwards to the ingress controller.
- The Kubernetes control plane must be able to pull the images. The currently published dev images were accessible anonymously at initialization.
- Both application `dev` workflows reference `adminweighty/gitops`. Configure a `GITOPS_TOKEN` with write access in each application repository before automated updates can work.
- Staging PostgreSQL runs only inside the staging namespace and persists data on this VM at `/var/lib/rightproperty/staging-postgres`. Its `postgres-credentials` Secret and the API `api-database` Secret must be provisioned separately; protect and back up the volume and secrets. This single-node hostPath is not highly available.
- Staging Elasticsearch (listing search) runs only inside the staging namespace as a single node, with data on this VM at `/var/lib/rightproperty/staging-elasticsearch` (owned by uid 1000). It has no Ingress. Its Secret `elasticsearch-credentials` holds `ELASTIC_PASSWORD` (the `elastic` superuser) and `ELASTICSEARCH_API_KEY` (the scoped key the API uses) and must be provisioned separately. PostgreSQL stays the source of truth: rebuild the index with the backend `reindex` command after a mapping change or data loss. Not set up: snapshots, TLS inside the cluster, monitoring.
- Staging MinIO is scaled to zero; its existing data remains at `/var/lib/rightproperty/staging-minio` and the API and worker use AWS S3 instead. Retain the MinIO data until a separate retention decision is made.
- Staging also runs two backend workers (`environments/staging/worker.yaml`, same image and settings as the API) and applies database migrations automatically as an Argo CD PreSync Job (`/app/migrate up`). Workers lease outbox events through PostgreSQL; delivery remains at least once. A failed migration stops the sync and leaves the running API untouched. After a search mapping change, rebuild the index with `kubectl -n rightproperty-staging exec deploy/worker -- /app/reindex`.

Validate with `kubectl kustomize environments/staging` and `kubectl kustomize environments/production`. The GitOps manifests do not include database passwords. Staging and production define Argo CD PreSync migration jobs using the exact API image. The production job becomes active only when the production Argo CD Application is created and synced. Provide an `api-database` Secret and reachable database before the first production sync; when using a transaction pooler, also provide `DATABASE_DIRECT_URL` for migrations. A failed migration blocks the sync, but does not roll back database changes or create backups. Maintain and test database backups separately.
