#!/usr/bin/env sh
set -eu

command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required" >&2; exit 1; }

echo "1/3 Scaling from 2 replicas to 4"
kubectl scale deployment/demo-app --replicas=4 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo --timeout=120s
kubectl get pods -n kube-demo -o wide

echo "2/3 Building and rolling out version 2.0.0"
docker build --build-arg APP_VERSION=2.0.0 -t kube-demo-python:2.0.0 .
if command -v minikube >/dev/null 2>&1 && minikube status >/dev/null 2>&1; then
  minikube image load kube-demo-python:2.0.0
fi
kubectl set image deployment/demo-app demo-app=kube-demo-python:2.0.0 -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo --timeout=120s
kubectl rollout history deployment/demo-app -n kube-demo

echo "3/3 Rolling back to the previous revision"
kubectl rollout undo deployment/demo-app -n kube-demo
kubectl rollout status deployment/demo-app -n kube-demo --timeout=120s
kubectl get deployment,pods -n kube-demo
