#!/usr/bin/env sh
set -eu

command -v minikube >/dev/null 2>&1 || { echo "minikube is required" >&2; exit 1; }
command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required" >&2; exit 1; }

minikube status >/dev/null 2>&1 || minikube start
minikube addons enable ingress

docker build --build-arg APP_VERSION=1.0.0 -t kube-demo-python:1.0.0 .
minikube image load kube-demo-python:1.0.0

kubectl apply -f k8s/00-namespace.yaml
kubectl apply -f k8s/01-configmap.yaml
kubectl apply -f k8s/02-secret.yaml
kubectl apply -f k8s/03-pvc.yaml
kubectl apply -f k8s/04-deployment.yaml
kubectl apply -f k8s/05-service.yaml
kubectl apply -f k8s/06-ingress.yaml
kubectl rollout status deployment/demo-app -n kube-demo --timeout=120s

echo "Deployment is ready."
echo "macOS/Windows with the Docker driver: keep 'minikube tunnel' running, map 127.0.0.1 to kube-demo.local, then open http://kube-demo.local"
echo "Linux: map the output of 'minikube ip' to kube-demo.local, then open http://kube-demo.local"
