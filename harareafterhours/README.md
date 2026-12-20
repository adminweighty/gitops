# Harare After Hours production (moved from Sevalla)

| Component | Source repo (branch `production`) | Image | Public host |
| --- | --- | --- | --- |
| Go campaign API, landing, privacy, NPC proxy | `adminweighty/harareafterhours` (`backend/`) | `ghcr.io/adminweighty/harareafterhours-api` | `https://harareafterhours.weightypremiersolutions.com` |

Namespace `harareafterhours-production`, Argo CD Application `argocd/harareafterhours-production.yaml`.
Each push to the app repo's `production` branch builds `backend/Dockerfile`, pushes `sha-<commit>`
to GHCR and rewrites the tag in `harareafterhours/environments/production/kustomization.yaml`
(component `harareafterhours-api`).

## One-time setup on the cluster

No credentials belong in this repo.

1. DNS: an `A` record `harareafterhours.weightypremiersolutions.com -> 169.58.234.213`
   (the `weightypremiersolutions.com` zone is on ns01/ns02.hkdns.host).
2. Namespace and settings Secret, from the Sevalla environment variables (at least
   `DATABASE_URL`; also `CORS_ORIGIN`, and `NPC_*` if the NPC proxy is used):

   ```sh
   kubectl create namespace harareafterhours-production
   kubectl -n harareafterhours-production create secret generic harareafterhours-api-env \
     --from-env-file=harareafterhours.env
   ```

3. Only if the GHCR package is private: pull secret `ghcr-pull` (token with `read:packages`).
4. Host Nginx: `/etc/nginx/sites-enabled/harareafterhours` proxies to Traefik on
   `127.0.0.1:18080` like InvoiceHuru; issue the certificate once DNS resolves.
5. Once the image is published (tag no longer `pending`):
   `kubectl apply -f argocd/harareafterhours-production.yaml`

## Checks

```sh
kubectl -n harareafterhours-production get pods
curl -fsS https://harareafterhours.weightypremiersolutions.com/health
```
