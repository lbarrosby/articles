#!/bin/bash
# uso: versoes.sh PREFIXO  - registra versoes exatas do ambiente em raw/versoes-PREFIXO.txt
cd /root/lab-ebpf; . ./s.sh; P=$1
{ echo "## data"; date -u
  echo "## host"; pveversion; uname -r; kvm --version | head -1; lscpu | grep -E "Model name|Socket|Core|Thread|^CPU\(s\)"; free -m | sed -n 1,3p; cat /proc/loadavg
  echo "## vm config"; for v in 162 163; do qm config $v | grep -E "^(name|cores|sockets|cpu|memory|balloon|net0|scsi0|numa):" | sed -E 's/virtio=[0-9A-F:]+/virtio=XX/'; done
  for h in cp_ w1_; do echo "## $h"; $h "hostname; uname -r; grep PRETTY /etc/os-release; nproc; free -m | sed -n 2p; k3s --version; sudo iptables --version; sudo k3s crictl version 2>/dev/null | grep -E 'RuntimeVersion'; sudo k3s crictl images --digests 2>/dev/null; (command -v helm >/dev/null && helm version --short) || true"; done
  echo "## cluster"; cp_ "kubectl version; kubectl get nodes -o wide; kubectl get pods -A -o wide; sudo journalctl -u k3s --no-pager | grep -E 'Using iptables Proxier|Starting network policy controller version' | tail -2"
  echo "## carga"; cp_ "kubectl -n bench exec cli -- fortio version; kubectl -n bench exec probe2 -- python3 --version"
  case $P in B*) echo "## cilium"; cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm list -A; kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg version; kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status" ;; esac
} > raw/versoes-$P.txt 2>&1
