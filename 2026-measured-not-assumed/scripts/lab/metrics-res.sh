#!/bin/bash
# sets metrics-server --metric-resolution (e.g. 15s or 60s) and waits until it is serving again
K="/opt/k8s-tested-lab/bin/kubectl --kubeconfig /opt/k8s-tested-lab/kubeconfig -n kube-system"
cur=$($K get deploy metrics-server -o jsonpath='{.spec.template.spec.containers[0].args}' | grep -o 'metric-resolution=[0-9a-z]*')
if [ "$cur" != "metric-resolution=$1" ]; then
  $K get deploy metrics-server -o json | sed "s/--metric-resolution=[0-9a-z]*/--metric-resolution=$1/" | $K replace -f - >/dev/null
  $K rollout status deploy/metrics-server --timeout=180s >/dev/null
fi
for i in $(seq 1 60); do $K top pod >/dev/null 2>&1 && break; sleep 5; done
echo "metrics-server resolution now: $($K get deploy metrics-server -o jsonpath='{.spec.template.spec.containers[0].args}' | grep -o 'metric-resolution=[0-9a-z]*')"
