#!/bin/bash
# Reinstala o cluster com Cilium (eBPF, kube-proxy replacement), mesmas VMs e mesma versão do k3s
set -eu; cd /root/lab-ebpf; . ./s.sh
w1_ "sudo /usr/local/bin/k3s-agent-uninstall.sh >/dev/null 2>&1 || true"
cp_ "sudo /usr/local/bin/k3s-uninstall.sh >/dev/null 2>&1 || true"
for h in cp_ w1_; do $h "sudo ip link del flannel.1 2>/dev/null; sudo ip link del cni0 2>/dev/null; sudo iptables -F; sudo iptables -t nat -F; sudo iptables -t mangle -F; sudo iptables -X; sudo iptables -t nat -X; true"; done
cp_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 sh -s - server --disable traefik --disable servicelb --flannel-backend=none --disable-network-policy --disable-kube-proxy --write-kubeconfig-mode 644 --node-ip 192.0.2.11 >/tmp/k3s.log 2>&1; sudo cat /var/lib/rancher/k3s/server/node-token" > /tmp/tokB.txt
TOK=$(tail -1 /tmp/tokB.txt)
w1_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 K3S_URL=https://192.0.2.11:6443 K3S_TOKEN=$TOK sh -s - agent --node-ip 192.0.2.12 >/tmp/k3s.log 2>&1"
cp_ "command -v helm >/dev/null || (curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash >/dev/null 2>&1)"
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm repo add cilium https://helm.cilium.io >/dev/null 2>&1; helm repo update >/dev/null; helm search repo cilium/cilium | head -2; helm search repo cilium/tetragon | head -2"
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm install cilium cilium/cilium -n kube-system --set kubeProxyReplacement=true --set k8sServiceHost=192.0.2.11 --set k8sServicePort=6443 --set ipam.operator.clusterPoolIPv4PodCIDRList=10.42.0.0/16 --set operator.replicas=1 --set hubble.enabled=false --set routingMode=tunnel --set tunnelProtocol=vxlan --wait --timeout 10m >/dev/null && kubectl -n kube-system get pods -o wide"
