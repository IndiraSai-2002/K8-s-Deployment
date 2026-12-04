#!/usr/bin/env sh
# Remove stale kubectl contexts left behind by deleted kind clusters.
#
# Deleting a kind cluster does NOT remove its kubeconfig entry. The dead context
# can stay *current*, so every kubectl command then fails with
#   "The connection to the server 127.0.0.1:xxxxx was refused"
# which looks like a broken install but is only a stale context.
#
# Safe to re-run: each delete is best-effort and ignores "not found".
#
# Usage:
#   ./scripts/clean-contexts.sh              # clean the known demo contexts
#   ./scripts/clean-contexts.sh foo bar      # clean the names you pass instead
set -eu

command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required" >&2; exit 1; }

# Default set: the contexts this assignment has created over time.
DEFAULT_CONTEXTS="kind-cicd-demo kind-kaushal kind-kaushkindcluster kind-kube-demo-class kube-demo"

if [ "$#" -gt 0 ]; then
  CONTEXTS="$*"
else
  CONTEXTS="$DEFAULT_CONTEXTS"
fi

echo "=== contexts before ==="
kubectl config get-contexts

for c in $CONTEXTS; do
  kubectl config delete-context "$c" 2>/dev/null || true
  kubectl config delete-cluster "$c" 2>/dev/null || true
  kubectl config delete-user    "$c" 2>/dev/null || true
done

echo
echo "=== contexts after ==="        # expect: no kind-* rows left
kubectl config get-contexts
