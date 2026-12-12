#!/bin/bash
# reinicia as duas VMs do laboratorio por dentro (estado limpo de rede/BPF) e espera o ssh voltar
cd /root/lab-ebpf; . ./s.sh
for h in cp_ w1_; do $h "sudo rm -rf /etc/cni/net.d /opt/cni /var/lib/cni; sudo systemctl reboot" || true; done
sleep 25
for h in cp_ w1_; do for i in $(seq 1 60); do $h "true" 2>/dev/null && break; sleep 5; done; done
sleep 20
for h in cp_ w1_; do $h "sudo fstrim -a 2>/dev/null; true"; done   # devolve ao thin pool do host os blocos liberados pelo uninstall
for h in cp_ w1_; do $h "uptime; ip -br link | awk '{print \$1}' | tr '\n' ' '; echo; sudo iptables-save | wc -l"; done
