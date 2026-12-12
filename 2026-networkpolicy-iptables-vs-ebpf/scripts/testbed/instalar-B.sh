#!/bin/bash
# Reinstala o cluster com Cilium (eBPF, kube-proxy replacement), mesmas VMs e mesma versao do k3s.
# Correcoes de 2026-12-11 sobre o script original de 29/11 (original preservado em backup-A-2026-11-29/):
#  1. reboot das VMs depois do uninstall (esperar-vms.sh), em vez de so "iptables -F", para estado limpo;
#  2. versao do chart do Cilium fixada por CILIUM_VERSION (a primeira instalacao grava a versao em raw/cilium-versao.txt);
#  3. espera os dois nos ficarem Ready; token do k3s apagado de /tmp ao final.
set -eu; cd /root/lab-ebpf; . ./s.sh
w1_ "sudo /usr/local/bin/k3s-agent-uninstall.sh >/dev/null 2>&1 || true"
cp_ "sudo /usr/local/bin/k3s-uninstall.sh >/dev/null 2>&1 || true"
./esperar-vms.sh
cp_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 sh -s - server --disable traefik --disable servicelb --flannel-backend=none --disable-network-policy --disable-kube-proxy --write-kubeconfig-mode 644 --node-ip 192.0.2.11 >/tmp/k3s.log 2>&1; sudo cat /var/lib/rancher/k3s/server/node-token" > /tmp/tokB.txt
TOK=$(tail -1 /tmp/tokB.txt)
w1_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 K3S_URL=https://192.0.2.11:6443 K3S_TOKEN=$TOK sh -s - agent --node-ip 192.0.2.12 >/tmp/k3s.log 2>&1"
rm -f /tmp/tokB.txt
cp_ "command -v helm >/dev/null || (curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash >/dev/null 2>&1)"
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm repo add cilium https://helm.cilium.io >/dev/null 2>&1; helm repo update >/dev/null; helm search repo cilium/cilium | head -2; helm search repo cilium/tetragon | head -2"
V=${CILIUM_VERSION:-$(cat raw/cilium-versao.txt 2>/dev/null || true)}
[ -n "$V" ] || V=$(cp_ "helm search repo cilium/cilium -o json" | python3 -c "import json,sys;print(json.load(sys.stdin)[0]['version'])")
echo "$V" > raw/cilium-versao.txt; echo "chart cilium versao $V"
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm install cilium cilium/cilium --version $V -n kube-system --set kubeProxyReplacement=true --set k8sServiceHost=192.0.2.11 --set k8sServicePort=6443 --set ipam.operator.clusterPoolIPv4PodCIDRList=10.42.0.0/16 --set operator.replicas=1 --set hubble.enabled=false --set routingMode=tunnel --set tunnelProtocol=vxlan --wait --timeout 10m >/dev/null && kubectl -n kube-system get pods -o wide"
for i in $(seq 1 60); do n=$(cp_ "kubectl get nodes --no-headers 2>/dev/null | grep -c ' Ready'" || true); [ "$n" = "2" ] && break; sleep 5; done
cp_ "kubectl get nodes -o wide"
