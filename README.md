# Kubernetes Deployment Assignment

A small, dependency-free Python web application that demonstrates all required Kubernetes resources and operations: **Namespace, ConfigMap, Secret, PVC, Deployment, Service, Ingress, scaling, rolling update, and rollback**.

## Architecture

![Ingress architecture](image/ingress-architecture.png)

Traffic reaches the app only through the nginx Ingress controller: the `demo-app`
Service is `ClusterIP`, which is not reachable from outside the cluster.
See [step.md](step.md) for the full runbook.

The page displays its current image version, Pod name, Namespace, ConfigMap content, Secret content, and a visit count saved on the PVC. Refreshing after scaling also shows requests being handled by different Pods.

## Visual guide

Five teaching slides covering the project end to end. Open each full size for the detail.

| # | Slide | Covers |
|---|---|---|
| 1 | [Project explained](image/Deplyoment1.png) | Big picture, file relationships, runtime flow, prerequisites |
| 2 | [YAML deep dive, part 1](image/Deplyoment2.png) | `00-namespace` → `04-deployment`: Namespace, ConfigMap, Secret, PVC |
| 3 | [YAML deep dive, part 2](image/Deplyoment3.png) | Deployment advanced tags, Service, Ingress, how to run |
| 4 | [Roles and creation flow](image/role_creattion.png) | What each part does, who creates it, how they connect |
| 5 | [kind cluster and port flow](image/portflow.png) | Cluster creation, `ingress-ready`, desktop → node → Ingress → Service → Pod |

![Project explained](image/Deplyoment1.png)

![YAML deep dive part 1](image/Deplyoment2.png)

![YAML deep dive part 2](image/Deplyoment3.png)

![Roles and creation flow](image/role_creattion.png)

![kind cluster and port flow](image/portflow.png)

## Project structure

```text
.
├── src/app.py                          # Python web application
├── test/test_app.py                    # Python application tests
├── Dockerfile                          # Container image definition
├── step.md                             # Full demo runbook (kind), start here
├── image/
│   ├── ingress-architecture.png        # Request path: browser → controller → Service → Pod
│   ├── ingress-architecture.svg        # vector source for the PNG above
│   ├── Deplyoment1.png                 # Slide 1 — project explained
│   ├── Deplyoment2.png                 # Slide 2 — YAML deep dive, part 1
│   ├── Deplyoment3.png                 # Slide 3 — YAML deep dive, part 2
│   ├── role_creattion.png              # Slide 4 — roles and creation flow
│   └── portflow.png                    # Slide 5 — kind cluster and port flow
├── kind/
│   └── kind-demo.yaml                  # kind cluster config (ingress port mappings)
├── k8s/
│   ├── 00-namespace.yaml               # Isolated assignment namespace
│   ├── 01-configmap.yaml               # Non-sensitive runtime configuration
│   ├── 02-secret.yaml                  # Sensitive runtime configuration
│   ├── 03-pvc.yaml                     # Persistent storage request
│   ├── 04-deployment.yaml              # Pods and rollout policy
│   ├── 05-service.yaml                 # Stable internal network endpoint
│   └── 06-ingress.yaml                 # Host-based external HTTP route
└── scripts/
    ├── clean-contexts.sh               # Remove stale kubectl contexts (Step 0)
    ├── deploy-minikube.sh              # requires minikube — not usable on kind
    ├── deploy-docker-desktop.sh        # requires Docker Desktop Kubernetes
    └── demo-operations.sh              # minikube only — see step.md Demo 5 instead
```

## Prerequisites

Choose one local Kubernetes environment:

- Minikube, Docker, and `kubectl`; or
- Docker Desktop with Kubernetes enabled and `kubectl`.

Check the active cluster before deployment:

```bash
kubectl config current-context
kubectl get nodes
```

## Option A: live deployment on Minikube

Run the automated deployment:

```bash
chmod +x scripts/*.sh
./scripts/deploy-minikube.sh
```

The script starts Minikube when needed, enables its nginx Ingress controller, builds image `1.0.0`, loads it into Minikube, applies every manifest in dependency order, and waits for the rollout.

On macOS or Windows with Minikube's Docker driver, keep a tunnel running in a second terminal:

```bash
minikube tunnel
```

Add this entry to `/etc/hosts`:

```text
127.0.0.1 kube-demo.local
```

On Linux, a tunnel is normally unnecessary. Run `minikube ip` and map that IP to `kube-demo.local` instead. Open <http://kube-demo.local>. If the Ingress controller is still starting, wait until this command reports a running controller:

```bash
kubectl get pods -n ingress-nginx
```

## Option B: live deployment on Docker Desktop

Enable Kubernetes in Docker Desktop, select its context, and run:

```bash
kubectl config use-context docker-desktop
chmod +x scripts/*.sh
./scripts/deploy-docker-desktop.sh
```

Docker Desktop needs an nginx Ingress controller for the Ingress manifest. If one is not installed, the application is still reachable through the Service:

```bash
kubectl port-forward -n kube-demo service/demo-app 8080:80
```

Open <http://localhost:8080>. This fallback proves the Deployment and Service; install/enable an Ingress controller to demonstrate Ingress itself.

## Verify the live deployment

```bash
kubectl get all,pvc,configmap,secret,ingress -n kube-demo
kubectl get endpointslices -n kube-demo -l kubernetes.io/service-name=demo-app
kubectl describe deployment demo-app -n kube-demo
kubectl logs -n kube-demo -l app.kubernetes.io/name=demo-app --tail=20
curl http://kube-demo.local/healthz
curl http://kube-demo.local/api/info
```

Without editing `/etc/hosts`, command-line Ingress verification is also possible. Use `127.0.0.1` while `minikube tunnel` is running on macOS/Windows, or replace it with `minikube ip` on Linux:

```bash
curl --resolve kube-demo.local:80:127.0.0.1 http://kube-demo.local/healthz
```

Expected health response:

```json
{"status":"ok"}
```

## Required demonstrations

### 1. Scaling

Increase the number of Pods from two to four:

```bash
kubectl scale deployment/demo-app --replicas=4 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl get pods -n kube-demo -o wide
```

The final command should show four running Pods. The Service automatically adds all ready Pods as endpoints.

### 2. Rolling update

Build a second version. For Minikube, load it into the cluster after building:

```bash
docker build --build-arg APP_VERSION=2.0.0 -t kube-demo-python:2.0.0 .
minikube image load kube-demo-python:2.0.0
```

For Docker Desktop, the image build alone is sufficient. Start the rolling update and watch it:

```bash
kubectl set image deployment/demo-app demo-app=kube-demo-python:2.0.0 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl rollout history deployment/demo-app -n kube-demo
kubectl get pods -n kube-demo -w
```

The Deployment uses `maxUnavailable: 0` and `maxSurge: 1`, so Kubernetes creates a new Pod before removing an old one. Refresh the page to see version `2.0.0` after the rollout.

### 3. Rollback

Return to the previous working ReplicaSet:

```bash
kubectl rollout undo deployment/demo-app -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl rollout history deployment/demo-app -n kube-demo
```

Refresh the page; the version returns to `1.0.0`. The complete sequence can also be run with `./scripts/demo-operations.sh`.

## Explanation of every YAML file

All seven manifests live in [`k8s/`](k8s/) and are reproduced in full below, each followed by an explanation of what it does and why.

### `00-namespace.yaml`

```yaml
# k8s/00-namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kube-demo
  labels:
    app.kubernetes.io/part-of: kube-demo
```

Creates `kube-demo`, a logical boundary that groups and isolates all assignment resources. Every namespaced manifest explicitly uses this namespace.

### `01-configmap.yaml`

```yaml
# k8s/01-configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-app-config
  namespace: kube-demo
data:
  APP_TITLE: "Kubernetes Field Notes"
  APP_MESSAGE: "This text comes from a ConfigMap, without rebuilding the image."
```

Stores non-sensitive values (`APP_TITLE` and `APP_MESSAGE`) outside the image. `envFrom.configMapRef` in the Deployment injects both as environment variables. ConfigMap changes require Pods to be restarted when consumed as environment variables.

### `02-secret.yaml`

```yaml
# k8s/02-secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-app-secret
  namespace: kube-demo
type: Opaque
stringData:
  SUPPORT_EMAIL: "teacher@example.com"
```

Stores `SUPPORT_EMAIL` separately from normal configuration and injects it using `envFrom.secretRef`. `stringData` makes the educational manifest readable; the API server converts it to base64-backed `data`. Base64 is not encryption, so production systems should use encryption at rest and an external secret manager or sealed-secret workflow. The checked-in value is intentionally fake.

### `03-pvc.yaml`

```yaml
# k8s/03-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-app-data
  namespace: kube-demo
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Mi
```

Requests `100Mi` of storage with `ReadWriteOnce`. The local cluster's default StorageClass dynamically creates a PersistentVolume. The Deployment mounts it at `/data`, where the app appends visits to `visits.log`; data remains when Pods are replaced during updates.

### `04-deployment.yaml`

```yaml
# k8s/04-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-app
  namespace: kube-demo
  labels:
    app.kubernetes.io/name: demo-app
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: demo-app
  template:
    metadata:
      labels:
        app.kubernetes.io/name: demo-app
    spec:
      securityContext:
        fsGroup: 1000
      containers:
        - name: demo-app
          image: kube-demo-python:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 3000
          envFrom:
            - configMapRef:
                name: demo-app-config
            - secretRef:
                name: demo-app-secret
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: DATA_DIR
              value: /data
          volumeMounts:
            - name: app-data
              mountPath: /data
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
            runAsNonRoot: true
            runAsUser: 1000
            seccompProfile:
              type: RuntimeDefault
      volumes:
        - name: app-data
          persistentVolumeClaim:
            claimName: demo-app-data
```

Maintains two application replicas and recreates unhealthy Pods. Its label selector connects the Deployment to its Pods and the Service. It includes:

- A zero-downtime rolling strategy (`maxUnavailable: 0`, `maxSurge: 1`).
- ConfigMap and Secret environment injection.
- Downward API values for the Pod name and Namespace.
- PVC volume mounting.
- Readiness and liveness probes on `/healthz`.
- CPU/memory requests and limits.
- Non-root, capability-free container security settings.
- Five retained ReplicaSet revisions so rollback is possible.

### `05-service.yaml`

```yaml
# k8s/05-service.yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-app
  namespace: kube-demo
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: demo-app
  ports:
    - name: http
      port: 80
      targetPort: http
```

Creates a stable cluster DNS name and virtual IP. It selects the Pods by label, accepts traffic on port `80`, and forwards it to named container port `http` (`3000`). `ClusterIP` is correct because external access is handled by Ingress.

### `06-ingress.yaml`

```yaml
# k8s/06-ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-app
  namespace: kube-demo
spec:
  ingressClassName: nginx
  rules:
    - host: kube-demo.local
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-app
                port:
                  number: 80
```

Routes HTTP requests for `kube-demo.local` and path `/` to the `demo-app` Service on port `80`. An Ingress resource only defines routing rules; an nginx Ingress controller must also be running in the cluster.

## Local checks

Run the application tests:

```bash
python3 -m unittest discover -s test -v
```

Build and test the container without Kubernetes:

```bash
docker build -t kube-demo-python:1.0.0 .
docker run --rm -p 3000:3000 -e DATA_DIR=/tmp/data kube-demo-python:1.0.0
curl http://localhost:3000/healthz
```

## Cleanup

Deleting the Namespace removes all resources in the assignment, including the PVC and its data:

```bash
kubectl delete namespace kube-demo
minikube stop
```

## References

- [Deploy an application](https://kubernetes.io/docs/tutorials/kubernetes-basics/deploy-app/deploy-intro/)
- [Scale an application](https://kubernetes.io/docs/tutorials/kubernetes-basics/scale/scale-intro/)
- [Update and roll back a Deployment](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

---

## Steps to Run (kind)

The full runbook, including all nine demos and troubleshooting, is in **[step.md](step.md)**.
This section is the condensed command sequence. Run each block by hand, top to bottom, and
check the expected output before moving on.

> This machine has Docker, `kubectl`, and `kind`, but **not** `minikube`, and Docker
> Desktop's Kubernetes is not enabled. `scripts/deploy-minikube.sh`,
> `scripts/deploy-docker-desktop.sh`, and `scripts/demo-operations.sh` will **not** work here.

### Step 0 — Clear stale kubectl contexts

Deleting a kind cluster leaves its context behind. A dead context can stay *current*, so
`kubectl` then fails with `connection refused` — which looks like a broken install but is
only a stale context.

```bash
./scripts/clean-contexts.sh
```

### Step 1 — Create the cluster (~2–4 min, pulls ~900 MB)

```bash
cd ~/Desktop/ASSIGNMENT/Kubernetes_Deployement
kind create cluster --name kube-demo-class --config kind/kind-demo.yaml

kubectl config current-context                              # expect: kind-kube-demo-class
kubectl wait --for=condition=Ready node --all --timeout=180s
kubectl get nodes                                           # expect: 1 node, Ready
```

The `extraPortMappings` and the `ingress-ready=true` label in `kind/kind-demo.yaml` are what
make the Ingress reachable. A default `kind create cluster` will **not** work.

### Step 2 — Test, build, and load the image

```bash
python3 -m unittest discover -s test -v          # optional, expect: Ran 5 tests, OK

docker build --build-arg APP_VERSION=1.0.0 -t kube-demo-python:1.0.0 .
kind load docker-image kube-demo-python:1.0.0 --name kube-demo-class
```

`kind load` is the step most often forgotten. A kind node has its own containerd store and
cannot see local Docker images; without it the Pods fail with `ErrImageNeverPull`.

### Step 3 — Install the nginx Ingress controller

```bash
kubectl apply -f https://kind.sigs.k8s.io/examples/ingress/deploy-ingress-nginx.yaml

kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=180s
```

Verify it installed, and check its version:

```bash
kubectl get ingressclass                 # expect: nginx   k8s.io/ingress-nginx
kubectl get pods -n ingress-nginx        # expect: controller Pod 1/1 Running

kubectl exec -n ingress-nginx deploy/ingress-nginx-controller -- \
  /nginx-ingress-controller --version    # controller release + nginx version
```

`k8s/06-ingress.yaml` only declares routing *rules*. Without a controller they are inert —
the Ingress sits with an empty `ADDRESS` and nothing is served.

### Step 4 — Apply the manifests

The `00-`…`06-` prefixes make alphabetical order the correct dependency order:

```bash
kubectl apply -f k8s/
kubectl rollout status deployment/demo-app -n kube-demo --timeout=180s
kubectl get all,pvc,configmap,secret,ingress -n kube-demo
```

### Step 5 — Hosts entry, then verify

```bash
echo "127.0.0.1 kube-demo.local" | sudo tee -a /etc/hosts    # only command needing sudo

curl http://kube-demo.local/healthz      # expect: {"status":"ok"}
curl http://kube-demo.local/api/info
```

Then open <http://kube-demo.local>.

Fallback if host port 80 is taken — skips Ingress, still proves Deployment and Service:

```bash
kubectl port-forward -n kube-demo service/demo-app 8080:80
# open http://localhost:8080
```

### Checkpoints

| After | Command | Expected |
|---|---|---|
| Step 1 | `kubectl get nodes` | `kube-demo-class-control-plane   Ready` |
| Step 2 | `docker exec kube-demo-class-control-plane crictl images \| grep kube-demo` | image present inside the node |
| Step 3 | `kubectl get ingressclass` | `nginx   k8s.io/ingress-nginx` |
| Step 4 | `kubectl get pods -n kube-demo` | 2 Pods `Running`, `1/1` |
| Step 4 | `kubectl get pvc -n kube-demo` | `demo-app-data` is `Bound` |
| Step 4 | `kubectl get ingress -n kube-demo` | `demo-app` with a non-empty `ADDRESS` |
| Step 5 | `curl http://kube-demo.local/healthz` | `{"status":"ok"}` |

### The required operations

```bash
# Scaling
kubectl scale deployment/demo-app --replicas=4 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo

# Rolling update  (kind load is REQUIRED — do not use scripts/demo-operations.sh)
docker build --build-arg APP_VERSION=2.0.0 -t kube-demo-python:2.0.0 .
kind load docker-image kube-demo-python:2.0.0 --name kube-demo-class
kubectl set image deployment/demo-app demo-app=kube-demo-python:2.0.0 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo

# Rollback
kubectl rollout undo deployment/demo-app -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl rollout history deployment/demo-app -n kube-demo
```

See [step.md](step.md) for the remaining demos: ConfigMap/Secret injection, the Downward
API, self-healing, PVC persistence, probes, and Ingress host-header routing.

### Teardown

```bash
kubectl delete namespace kube-demo
kind delete cluster --name kube-demo-class
sudo sed -i '' '/kube-demo.local/d' /etc/hosts
docker rmi kube-demo-python:1.0.0 kube-demo-python:2.0.0 2>/dev/null
docker builder prune -a -f
```
