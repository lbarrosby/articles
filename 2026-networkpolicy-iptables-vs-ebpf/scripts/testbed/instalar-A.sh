#!/bin/bash
# Reinstala o cluster na configuracao A (k3s padrao: flannel vxlan + kube-proxy iptables + kube-router netpol),
# com os mesmos argumentos da instalacao original de 29/11 (lidos de k3s.service / k3s-agent.service)
set -eu; cd /root/lab-ebpf; . ./s.sh
w1_ "sudo /usr/local/bin/k3s-agent-uninstall.sh >/dev/null 2>&1 || true"
cp_ "sudo /usr/local/bin/k3s-uninstall.sh >/dev/null 2>&1 || true"
./esperar-vms.sh
cp_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 sh -s - server --disable traefik --disable servicelb --write-kubeconfig-mode 644 --node-ip 192.0.2.11 >/tmp/k3s.log 2>&1; sudo cat /var/lib/rancher/k3s/server/node-token" > /tmp/tokA.txt
TOK=$(tail -1 /tmp/tokA.txt)
w1_ "curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.33.6+k3s1 K3S_URL=https://192.0.2.11:6443 K3S_TOKEN=$TOK sh -s - agent --node-ip 192.0.2.12 >/tmp/k3s.log 2>&1"
rm -f /tmp/tokA.txt
for i in $(seq 1 60); do n=$(cp_ "kubectl get nodes --no-headers 2>/dev/null | grep -c ' Ready'" || true); [ "$n" = "2" ] && break; sleep 5; done
cp_ "kubectl get nodes -o wide"
