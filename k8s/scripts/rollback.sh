#!/usr/bin/env bash
set -euo pipefail

NAMESPACE=urban-mobility
TAG="${1:?Usage: rollback.sh IMAGE_TAG}"

for component in etl backend frontend
do
    kubectl set image deployment/"$component" \
        "$component=ghaithbhh/urban-mobility-$component:$TAG" \
        -n "$NAMESPACE"
done

for component in etl backend frontend
do
    kubectl rollout status deployment/"$component" \
        -n "$NAMESPACE" --timeout=300s
done

kubectl get pods -n "$NAMESPACE"
