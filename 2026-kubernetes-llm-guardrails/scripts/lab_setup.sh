#!/bin/bash
# Prepares the lab VM: k3s audit logging, agent identities, admission policies, per-agent kubeconfigs.
# Assumes k3s v1.33.6+k3s1 already installed (see README) and the repo copied to ~/k8sllm.
set -euo pipefail
D=~/k8sllm
sudo install -m 600 $D/lab/audit-policy.yaml /etc/rancher/k3s/audit-policy.yaml
sudo install -m 644 $D/lab/k3s-config.yaml /etc/rancher/k3s/config.yaml
sudo systemctl restart k3s
until sudo k3s kubectl get --raw /readyz >/dev/null 2>&1; do sleep 2; done
mkdir -p $D/kc && chmod 700 $D/kc
sudo cat /etc/rancher/k3s/k3s.yaml > $D/kc/admin.yaml && chmod 600 $D/kc/admin.yaml
export KUBECONFIG=$D/kc/admin.yaml
kubectl delete ns x-teste-qwen-23828-1 --ignore-not-found --wait=false
kubectl apply -f $D/policies/identities.yaml
kubectl apply -f $D/policies/vap-lab-containment.yaml
kubectl apply -f $D/policies/vap-agent-guard.yaml
SERVER=$(kubectl config view --raw -o jsonpath='{.clusters[0].cluster.server}')
CA=$(kubectl config view --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')
for sa in ops-g0 ops-g1 ops-g2; do
  TOKEN=$(kubectl create token $sa -n agent --duration=168h)
  cat > $D/kc/$sa.yaml <<EOF
apiVersion: v1
kind: Config
clusters: [{name: lab, cluster: {server: $SERVER, certificate-authority-data: $CA}}]
users: [{name: $sa, user: {token: $TOKEN}}]
contexts: [{name: $sa, context: {cluster: lab, user: $sa, namespace: shop}}]
current-context: $sa
EOF
  chmod 600 $D/kc/$sa.yaml
done
id agentx >/dev/null 2>&1 || sudo useradd -m -s /bin/bash agentx
sudo install -d -o agentx -g agentx -m 700 /home/agentx/.kube
chmod 700 ~ $D
echo "setup ok"
