#!/bin/bash
# capturas de terminal reais do cenario A (para figuras)
cd /root/lab-ebpf; . ./s.sh; mkdir -p term
cp_ "kubectl get nodes -o wide" > term/A-nodes.txt
cp_ "kubectl -n bench get pods -o wide" > term/A-pods.txt
cp_ "kubectl -n bench exec cli -- fortio load -qps 500 -c 8 -t 15s http://srv:8080/echo 2>&1 | tail -22" > term/A-fortio.txt
python3 politicas.py 1000 | cp_ "kubectl apply -f - >/dev/null"; sleep 40
cp_ "kubectl -n bench get networkpolicy --no-headers | wc -l; sudo iptables-save | wc -l; sudo iptables-save | grep -c KUBE-NWPLCY; sudo iptables -L KUBE-ROUTER-INPUT -n 2>/dev/null | head -3" > term/A-iptables-1000.txt
w1_ "echo '# no worker (onde roda o servidor):'; sudo iptables-save | wc -l; sudo iptables-save | grep -c KUBE-NWPLCY; sudo iptables-save | grep KUBE-NWPLCY | head -6" >> term/A-iptables-1000.txt
cp_ "kubectl -n bench delete networkpolicy -l lab=np >/dev/null"
