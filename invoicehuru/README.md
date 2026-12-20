# InvoiceHuru production (moved from Sevalla)

| Component | Source repo (branch `production`) | Image | Public host |
| --- | --- | --- | --- |
| Laravel API + scheduler | `adminweighty/invoicehurulikhuluapi` | `ghcr.io/adminweighty/invoicehuru-api` | `https://invoicehuru-api.weightypremiersolutions.com` |
| Next.js admin | `adminweighty/invoiceHuruAdmin` | `ghcr.io/adminweighty/invoicehuru-admin` | `https://invoicehuru-admin.weightypremiersolutions.com` |

Namespace `invoicehuru-production`, Argo CD Application `argocd/invoicehuru-production.yaml`.
The database stays on Neon PostgreSQL; nothing here runs a database.

Each push to an app repo's `production` branch builds the Dockerfile, pushes
`sha-<commit>` to GHCR and rewrites the tag in
`invoicehuru/environments/production/kustomization.yaml` via `scripts/set-image.py`
(component `invoicehuru-api` or `invoicehuru-admin`). Argo CD then runs the PreSync
`invoicehuru-migrate` Job (`php artisan migrate --force`) and rolls the pods.

## One-time setup on the cluster

Do these before applying the Argo CD Application. No credentials belong in this repo.

1. Namespace:

   ```sh
   kubectl create namespace invoicehuru-production
   ```

2. API settings Secret, from the Sevalla export (`export.env- Invoice Huru Api`). The
   manifests override `APP_URL`, `APP_ENV`, `APP_DEBUG`, `LOG_CHANNEL`,
   `PAYMENT_RECEIPT_BASE_URL`, `REVENUECAT_PRIVACY_URL`, `MAIL_FROM_NAME` and
   `VITE_APP_NAME`, so the export can be used unchanged. Keep the existing `APP_KEY`:
   regenerating it makes stored SmartPay credentials and receipt links unreadable.

   ```sh
   kubectl -n invoicehuru-production create secret generic invoicehuru-api-env \
     --from-env-file='export.env- Invoice Huru Api'
   ```

   To change a value later, recreate it with `--dry-run=client -o yaml | kubectl apply -f -`
   and restart: `kubectl -n invoicehuru-production rollout restart deploy`.

3. Only if the GHCR packages are private: a pull secret named `ghcr-pull`
   (a GitHub token with `read:packages`):

   ```sh
   kubectl -n invoicehuru-production create secret docker-registry ghcr-pull \
     --docker-server=ghcr.io --docker-username=adminweighty --docker-password=<token>
   ```

4. Host Nginx: add the two hostnames to the Nginx that terminates TLS on this VM, proxying
   to Traefik the same way as `rightproperty365.com`, and issue certificates once DNS
   resolves (for example `certbot --nginx -d invoicehuru-api.weightypremiersolutions.com
   -d invoicehuru-admin.weightypremiersolutions.com`). Forward `Host` and
   `X-Forwarded-Proto`.

5. Once both images have been published (tags no longer `pending`):

   ```sh
   kubectl apply -f argocd/invoicehuru-production.yaml
   ```

## Checks

```sh
kubectl -n invoicehuru-production get pods
kubectl -n invoicehuru-production logs job/invoicehuru-migrate
kubectl -n invoicehuru-production exec deploy/invoicehuru-api -- php artisan migrate:status
kubectl -n invoicehuru-production exec deploy/invoicehuru-scheduler -- php artisan schedule:list
curl -fsS https://invoicehuru-api.weightypremiersolutions.com/up
```

The scheduler must stay at exactly one replica, and Sevalla's scheduler process must be
stopped at cutover, or SmartPay polling and receipts run twice.
