#!/bin/bash
# uso: rodar.sh PREFIXO  (ex.: A = iptables/kube-router, B = cilium)
set -u; cd /root/lab-ebpf; . ./s.sh; P=$1; REPS=${REPS:-5}; DUR=${DUR:-30s}
{ date -u; cp_ "uname -a; kubectl version 2>/dev/null; kubectl get nodes -o wide; kubectl get pods -A -o wide"; } > raw/env-$P.txt 2>&1
cp_ "kubectl -n bench delete networkpolicy -l lab=np --ignore-not-found >/dev/null; kubectl -n bench delete networkpolicy allow-probe --ignore-not-found >/dev/null"
sleep 10
python3 bench.py ${P}-np0 $REPS $DUR
for N in 10 100 1000; do
  t0=$(date +%s.%N); python3 politicas.py $N | cp_ "kubectl apply -f - >/dev/null"; t1=$(date +%s.%N)
  echo "$P N=$N apply_s=$(echo "$t1-$t0" | bc)" >> raw/apply-times.txt
  sleep 30
  cp_ "sudo iptables-save 2>/dev/null | wc -l" > raw/iptables-linhas-${P}-np$N.txt; w1_ "sudo iptables-save 2>/dev/null | wc -l" >> raw/iptables-linhas-${P}-np$N.txt
  python3 bench.py ${P}-np$N $REPS $DUR
  python3 propagacao.py ${P}-np$N $REPS
  cp_ "kubectl -n bench delete networkpolicy -l lab=np >/dev/null"; sleep 20
done
echo "FIM $P $(date -u)"
