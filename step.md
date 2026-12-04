# Demo Runbook — Kubernetes Deployment Assignment

Every command needed to go from an empty machine to a running, browser-visible app,
plus the demos to show a class. **Run each block by hand, top to bottom.** Nothing here
is scripted. Check the expected output before moving on.

Targets **kind**, because this machine has Docker, `kubectl`, and `kind` but **not**
`minikube`, and Docker Desktop's Kubernetes is not enabled. `scripts/deploy-minikube.sh`
and `scripts/deploy-docker-desktop.sh` will **not** work here.

## Architecture

![Ingress architecture](image/ingress-architecture.png)

The request path from browser to Pod. Every hop is declared in a file in this repo — the
Service is `ClusterIP`, so the Ingress controller is the only way in from outside.

## Verified starting state — a cold start

Docker was fully pruned and the cluster deleted, so everything below runs from scratch.
Expect ~1 GB of downloads: `kindest/node` (~900 MB) in Step 1, `python:3.13-alpine`
(~50 MB) in Step 2. No build cache exists, so the first build is slow. One-time cost.

| Item | Status |
|---|---|
| Docker | running (29.5.2) |
| `kubectl` | installed (v1.34.1) |
| `kind` | installed (v0.32.0) — `minikube` is NOT installed |
| `python3` | installed (3.14) |
| Docker containers | **0** |
| Docker images | **0** |
| Cluster `kube-demo-class` | **does not exist** — Step 1 creates it |
| Image `kube-demo-python:1.0.0` | **not built** — Step 2 builds it |
| Ingress controller | **not installed** — Step 3 installs it |
| Host port 80 | free |
| `/etc/hosts` entry for `kube-demo.local` | not present |
| Stale kubectl contexts | **5 present, and the current one is dead** — clear in Step 0 |

Only Step 5's `/etc/hosts` line needs `sudo`. Everything else runs as your normal user.

---

# PART 1 — Bring the app up

## Step 0 — Clear stale kubectl contexts (do not skip this time)

Your current context `kind-kube-demo-class` points at a cluster that no longer exists.
Until Step 1 recreates it, every `kubectl` command fails with
`The connection to the server 127.0.0.1:xxxxx was refused`. That error means *wrong
context*, not a broken install.

Run the script:

```bash
./scripts/clean-contexts.sh
```

It prints the context list before and after. Expect no `kind-*` rows left afterwards.
Safe to re-run, and it takes optional names if you ever need a different set:
`./scripts/clean-contexts.sh some-other-context`.

<details>
<summary>Or do it by hand, if you prefer to show the class each command</summary>

```bash
kubectl config get-contexts

for c in kind-cicd-demo kind-kaushal kind-kaushkindcluster kind-kube-demo-class kube-demo; do
  kubectl config delete-context "$c" 2>/dev/null
  kubectl config delete-cluster "$c" 2>/dev/null
  kubectl config delete-user "$c" 2>/dev/null
done

kubectl config get-contexts        # expect: no kind-* rows left
```

</details>

## Step 1 — Create the cluster (~2–4 min, pulls ~900 MB)

```bash
cd ~/Desktop/ASSIGNMENT/Kubernetes_Deployement

kind create cluster --name kube-demo-class --config kind/kind-demo.yaml
```

**Why the custom config.** A plain `kind create cluster` cannot serve Ingress:

- `extraPortMappings` publishes the node's 80/443 onto your Mac's 80/443. Without it
  `http://kube-demo.local` has nothing to connect to.
- `node-labels: ingress-ready=true` is the nodeSelector the nginx controller Pod requires.
  Without it the controller Pod sits `Pending` forever.

Verify before moving on. The node is `NotReady` for the first ~20s while the CNI starts —
that is normal, wait for it:

```bash
kubectl config current-context               # expect: kind-kube-demo-class
kubectl wait --for=condition=Ready node --all --timeout=180s
kubectl get nodes                            # expect: 1 node, Ready
```

## Step 2 — Run tests, build the image, load it into kind

```bash
python3 -m unittest discover -s test -v      # optional, expect: Ran 5 tests, OK

docker build --build-arg APP_VERSION=1.0.0 -t kube-demo-python:1.0.0 .
kind load docker-image kube-demo-python:1.0.0 --name kube-demo-class
```

**`kind load` is the step students most often forget.** A kind node has its own containerd
image store and cannot see your local Docker images. The Deployment sets
`imagePullPolicy: IfNotPresent` with no registry, so if the image is not inside the node
the Pods fail with `ErrImageNeverPull` / `ImagePullBackOff`.

Verify it actually landed *inside the node*, not just in Docker:

```bash
docker images | grep kube-demo                                          # host store
docker exec kube-demo-class-control-plane crictl images | grep kube-demo # node store
```

## Step 3 — Install the nginx Ingress controller

`k8s/06-ingress.yaml` only declares routing *rules*. Rules do nothing without a controller
running to enforce them — the Ingress would just sit with an empty `ADDRESS` column.

```bash
kubectl apply -f https://kind.sigs.k8s.io/examples/ingress/deploy-ingress-nginx.yaml

kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=180s
```

### How to check whether Ingress is installed

Four independent checks, fastest first:

```bash
# 1. Is an IngressClass registered?  (the single fastest signal)
kubectl get ingressclass
#    expect: NAME=nginx  CONTROLLER=k8s.io/ingress-nginx
#    "No resources found" => NOT installed

# 2. Is the controller Pod running?
kubectl get pods -n ingress-nginx
#    expect: ingress-nginx-controller-...  1/1  Running

# 3. Is its Service present?
kubectl get svc -n ingress-nginx

# 4. Does the namespace even exist?
kubectl get ns ingress-nginx
```

The class name `nginx` must match `spec.ingressClassName: nginx` in `k8s/06-ingress.yaml`.
If they differ, the Ingress is ignored silently — no error, just a 404.

## Step 4 — Apply the manifests

The `00-`…`06-` numeric prefixes make alphabetical order the correct dependency order, so
one directory apply is safe:

```bash
kubectl apply -f k8s/
kubectl rollout status deployment/demo-app -n kube-demo --timeout=180s
```

Or one at a time, to narrate each object to the class:

```bash
kubectl apply -f k8s/00-namespace.yaml     # Namespace   kube-demo
kubectl apply -f k8s/01-configmap.yaml     # ConfigMap   demo-app-config  (APP_TITLE, APP_MESSAGE)
kubectl apply -f k8s/02-secret.yaml        # Secret      demo-app-secret  (SUPPORT_EMAIL)
kubectl apply -f k8s/03-pvc.yaml           # PVC         demo-app-data    (100Mi, RWO)
kubectl apply -f k8s/04-deployment.yaml    # Deployment  demo-app         (2 replicas)
kubectl apply -f k8s/05-service.yaml       # Service     demo-app         (ClusterIP :80 -> :3000)
kubectl apply -f k8s/06-ingress.yaml       # Ingress     demo-app         (kube-demo.local)

kubectl rollout status deployment/demo-app -n kube-demo --timeout=180s
```

Show everything that was created:

```bash
kubectl get all,pvc,configmap,secret,ingress -n kube-demo
```

## Step 5 — Hosts entry, then verify

The Ingress matches on `host: kube-demo.local`, so the browser must send that exact
`Host:` header. Your Mac needs to resolve the name to itself:

```bash
echo "127.0.0.1 kube-demo.local" | sudo tee -a /etc/hosts     # prompts for your password
```

```bash
curl http://kube-demo.local/healthz        # expect: {"status":"ok"}
curl http://kube-demo.local/api/info       # expect: JSON with title, version, podName, ...
```

Then open <http://kube-demo.local> in a browser.

**Fallback if host port 80 is taken.** Skips Ingress entirely but still proves the
Deployment and Service:

```bash
kubectl port-forward -n kube-demo service/demo-app 8080:80
# open http://localhost:8080
```

## Checkpoints

Stop and fix before continuing if any of these does not match.

| After | Command | Expected |
|---|---|---|
| Step 0 | `kubectl config get-contexts` | no stale `kind-*` rows |
| Step 1 | `kubectl get nodes` | `kube-demo-class-control-plane   Ready   control-plane` |
| Step 2 | `docker images \| grep kube-demo` | `kube-demo-python:1.0.0` listed |
| Step 2 | `docker exec kube-demo-class-control-plane crictl images \| grep kube-demo` | image present inside node |
| Step 3 | `kubectl get ingressclass` | `nginx   k8s.io/ingress-nginx` |
| Step 3 | `kubectl get pods -n ingress-nginx` | controller Pod `Running`, `1/1` |
| Step 4 | `kubectl get pods -n kube-demo` | 2 Pods `Running`, `1/1` |
| Step 4 | `kubectl get pvc -n kube-demo` | `demo-app-data` is `Bound` |
| Step 4 | `kubectl get ingress -n kube-demo` | `demo-app` with a non-empty `ADDRESS` |
| Step 5 | `curl http://kube-demo.local/healthz` | `{"status":"ok"}` |

---

# PART 2 — The demos

The app serves three routes (`src/app.py`): `/` the HTML page, `/healthz` the probe
endpoint, `/api/info` the JSON view of all injected config.

## Demo 1 — ConfigMap and Secret become environment variables

Change app text with no image rebuild — the whole point of a ConfigMap.

```bash
# What the app sees, as JSON
curl -s http://kube-demo.local/api/info

# The ConfigMap behind APP_TITLE / APP_MESSAGE
kubectl get configmap demo-app-config -n kube-demo -o yaml

# A Secret is base64, NOT encrypted — good teaching moment
kubectl get secret demo-app-secret -n kube-demo -o yaml
kubectl get secret demo-app-secret -n kube-demo -o jsonpath='{.data.SUPPORT_EMAIL}' | base64 -d; echo

# Edit the title live, then restart to pick it up
kubectl edit configmap demo-app-config -n kube-demo
kubectl rollout restart deployment/demo-app -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
```

**Point at the screen:** refresh the browser — the heading changed, and the image was
never rebuilt. `envFrom` injects the whole ConfigMap and Secret as env vars.

> Env vars are read at container start, so a ConfigMap edit needs a `rollout restart`.
> Mounted-as-volume ConfigMaps update live; env vars do not.

## Demo 2 — The Downward API

The Pod is told its own identity by Kubernetes, not by the image:

```bash
kubectl exec -n kube-demo deploy/demo-app -- env | grep POD_
```

That `POD_NAME` is what the browser page prints in its **Pod** card.

## Demo 3 — Scaling and load balancing

```bash
kubectl scale deployment/demo-app --replicas=4 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl get pods -n kube-demo -o wide
```

**Point at the screen:** refresh the browser repeatedly — the **Pod** card changes value.
That is the Service load-balancing across four endpoints. Confirm the endpoint list grew:

```bash
kubectl get endpointslices -n kube-demo -l kubernetes.io/service-name=demo-app
```

Scale back down when done:

```bash
kubectl scale deployment/demo-app --replicas=2 -n kube-demo
```

## Demo 4 — Self-healing

```bash
# Watch in a SECOND terminal
kubectl get pods -n kube-demo -w

# Then, in the first terminal, kill one Pod
kubectl delete pod -n kube-demo -l app.kubernetes.io/name=demo-app --field-selector status.phase=Running
```

**Point at the screen:** the ReplicaSet creates a replacement within seconds. You never
asked it to — the Deployment's declared `replicas: 2` is continuously reconciled.

## Demo 5 — Rolling update (zero downtime)

```bash
docker build --build-arg APP_VERSION=2.0.0 -t kube-demo-python:2.0.0 .
kind load docker-image kube-demo-python:2.0.0 --name kube-demo-class   # REQUIRED on kind
```

Leave this running in a **second terminal**:

```bash
kubectl get pods -n kube-demo -w
```

Back in the first terminal:

```bash
kubectl set image deployment/demo-app demo-app=kube-demo-python:2.0.0 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl rollout history deployment/demo-app -n kube-demo
```

**Point at the screen:** in the watch window a new Pod reaches `Running` *before* an old
one terminates. That is `maxUnavailable: 0` with `maxSurge: 1` from `04-deployment.yaml`.
The browser never errors, and the **Version** card flips to `2.0.0`.

Optional — prove zero downtime with a live request loop in a third terminal:

```bash
while true; do curl -s -o /dev/null -w "%{http_code} " http://kube-demo.local/healthz; sleep 0.3; done
# expect: an unbroken stream of 200s straight through the rollout
```

## Demo 6 — Rollback

```bash
kubectl rollout undo deployment/demo-app -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo
kubectl rollout history deployment/demo-app -n kube-demo
```

Refresh the page: **Version** returns to `1.0.0`.

## Demo 7 — PersistentVolume survives everything

Note the **PVC visits** counter on the page kept climbing through the scale, the update,
the rollback, and the deleted Pod. The counter lives in `/data/visits.log` on the PVC,
not in the container.

```bash
kubectl get pvc,pv -n kube-demo
kubectl exec -n kube-demo deploy/demo-app -- sh -c 'wc -l /data/visits.log'

# Delete every Pod, then re-check — the count does NOT reset
kubectl delete pod -n kube-demo -l app.kubernetes.io/name=demo-app
kubectl rollout status deployment/demo-app -n kube-demo
kubectl exec -n kube-demo deploy/demo-app -- sh -c 'wc -l /data/visits.log'
```

> `accessModes: ReadWriteOnce` means one node may mount it read-write. It works here
> because this is a single-node cluster and all Pods land on that node.

## Demo 8 — Probes and security context

```bash
# Probe definitions and recent events
kubectl describe deployment demo-app -n kube-demo
kubectl describe pod -n kube-demo -l app.kubernetes.io/name=demo-app | sed -n '/Events/,$p'

# Application logs, all replicas at once
kubectl logs -n kube-demo -l app.kubernetes.io/name=demo-app --tail=20

# The container runs as a non-root user with all capabilities dropped
kubectl exec -n kube-demo deploy/demo-app -- id      # expect: uid=1000 gid=1000
```

Break readiness on purpose to show the Service ejecting a Pod:

```bash
kubectl exec -n kube-demo deploy/demo-app -- sh -c 'kill 1'
kubectl get pods -n kube-demo -w
```

## Demo 9 — Ingress routing itself

```bash
kubectl describe ingress demo-app -n kube-demo

# The Host header is what routes. Wrong host => 404 from nginx:
curl -s -o /dev/null -w "%{http_code}\n" http://localhost/healthz                          # 404
curl -s -o /dev/null -w "%{http_code}\n" -H "Host: kube-demo.local" http://localhost/healthz  # 200
```

**Point at the screen:** that pair is the clearest proof of what an Ingress actually does —
same IP, same port, same controller; only the `Host:` header differs.

---

# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `connection to the server ... refused` | Wrong or stale kubectl context | `kubectl config use-context kind-kube-demo-class`; see Step 0 |
| `ErrImageNeverPull` / `ImagePullBackOff` | Image not loaded into kind | `kind load docker-image kube-demo-python:<tag> --name kube-demo-class` |
| Ingress controller Pod stuck `Pending` | Node missing `ingress-ready=true` | Cluster was made without the Step 1 config — recreate it |
| `kubectl get ingressclass` empty | Controller not installed | Re-run Step 3 |
| 404 from nginx | Controller not ready, or wrong `Host:` header | `kubectl get pods -n ingress-nginx`; use `kube-demo.local`, not `localhost` |
| Ingress `ADDRESS` stays empty | No controller acting on the rules | Re-run Step 3 |
| `kube-demo.local` does not resolve | `/etc/hosts` entry missing | `echo "127.0.0.1 kube-demo.local" \| sudo tee -a /etc/hosts` |
| Connection refused on port 80 | Another process holds host port 80 | `lsof -nP -iTCP:80 -sTCP:LISTEN`, or use the `port-forward` fallback |
| Pod stuck `Pending` | PVC not bound | `kubectl describe pvc demo-app-data -n kube-demo` |
| Rollout hangs at 1/2 updated | New image missing from node | `kind load` the new tag, then `kubectl rollout status` again |

> **Do not use `./scripts/demo-operations.sh` on this machine.** It calls
> `minikube image load`, so on kind the `2.0.0` image never reaches the cluster and the
> rollout fails with an image pull error. Run the Demo 5 commands by hand instead.

---

# Reclaiming disk space

Deleting images frees very little. Docker's **build cache** is what accumulates: BuildKit
keeps every intermediate layer after `docker rmi`, so it grows without bound.

```bash
docker system df          # summary
docker system df -v       # per-image, per-volume, per-cache-entry breakdown
```

Safe, targeted reclaim:

```bash
docker builder prune -a -f                     # drop ALL build cache
docker builder prune --filter until=168h -f    # or only cache older than 7 days
docker volume ls -f dangling=true              # inspect before removing any volume
```

Avoid `docker system prune -a --volumes` while a kind cluster is running — it takes the
`kindest/node` image with it, costing a ~900 MB re-download next time.

On macOS `Docker.raw` reports a huge size (e.g. 228 GB) but is a **sparse file** — that is
its ceiling, not real usage. Trust `du -sh`, not `ls -lh`:

```bash
du -sh ~/Library/Containers/com.docker.docker/Data
```

An image loaded into a kind node lives in that node's containerd store, separate from
Docker's image store — pruning Docker does **not** remove it. Deleting the cluster does.

---

# Full teardown

```bash
kubectl delete namespace kube-demo
kind delete cluster --name kube-demo-class
sudo sed -i '' '/kube-demo.local/d' /etc/hosts
docker rmi kube-demo-python:1.0.0 kube-demo-python:2.0.0 2>/dev/null
docker builder prune -a -f
```

After a full teardown, return to Step 0 — the whole runbook assumes nothing exists.
`kind/kind-demo.yaml` is version-controlled and is not removed by teardown.
