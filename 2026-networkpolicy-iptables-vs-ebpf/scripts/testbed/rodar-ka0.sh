#!/bin/bash
# uso: rodar-ka0.sh PREFIXO (AK ou BK) - experimento exploratorio sem keep-alive, mesmos niveis de politica
set -u; cd /root/lab-ebpf; . ./s.sh; P=$1; REPS=${REPS:-5}; DUR=${DUR:-30s}
{ date -u; cp_ "uname -a; kubectl get nodes -o wide; kubectl get pods -A -o wide"; } > raw/env-$P.txt 2>&1
cp_ "kubectl -n bench delete networkpolicy -l lab=np --ignore-not-found >/dev/null; kubectl -n bench delete networkpolicy allow-probe --ignore-not-found >/dev/null"
sleep 10
python3 bench-ka0.py ${P}-np0 $REPS $DUR
for N in 10 100 1000; do
  python3 politicas.py $N | cp_ "kubectl apply -f - >/dev/null"
  sleep 30
  python3 bench-ka0.py ${P}-np$N $REPS $DUR
  cp_ "kubectl -n bench delete networkpolicy -l lab=np >/dev/null"; sleep 20
done
echo "FIM $P $(date -u)"
