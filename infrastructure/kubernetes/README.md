# Local Kubernetes profile

For a disposable local kind cluster only. No ingress, external service, live provider, background workers or cloud resources. Keep the API at one replica while migration runs in its init container; production needs a separately coordinated migration job, real readiness checks, encrypted secret storage, network policy enforcement, TLS, backups, and a proper identity flow.

Build and load images:
```sh
kind create cluster --name xportready
docker build -t xportready-api:local .
docker build --build-arg API_UPSTREAM=http://web:8000 -t xportready-frontend:local frontend
kind load docker-image --name xportready xportready-api:local xportready-frontend:local
kubectl apply -f infrastructure/kubernetes/namespace.yaml
```

Create a random local database password and Secret. Do not commit it. Run in a private shell; this is a local demo, not a managed secret system.
```sh
password=$(openssl rand -hex 24)
kubectl -n xportready create secret generic app-secrets \
  --from-literal=POSTGRES_PASSWORD="$password" \
  --from-literal=DATABASE_URL="postgresql+psycopg://xportready:$password@db:5432/xportready"
unset password
kubectl apply -k infrastructure/kubernetes
kubectl -n xportready rollout status deployment/db --timeout=180s
kubectl -n xportready rollout status deployment/api --timeout=180s
kubectl -n xportready rollout status deployment/frontend --timeout=180s
kubectl -n xportready port-forward svc/frontend 3000:3000
```

Open http://localhost:3000. Registration is disabled by default. For synthetic local accounts only, temporarily enable it using `kubectl -n xportready set env deployment/api XPORTREADY_ALLOW_REGISTRATION=true`, register through the UI, then set it to false again. Never reuse this HTTP/cookie configuration on a public network. Readiness currently checks process health, not database and Redis dependencies.

To remove the disposable cluster (deletes its data): `kind delete cluster --name xportready`.
