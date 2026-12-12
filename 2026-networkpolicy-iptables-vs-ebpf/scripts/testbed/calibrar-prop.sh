#!/bin/bash
# Calibracao do harness de propagacao: quanto tempo passa entre a leitura do relogio (t_apply) e o retorno do
# kubectl apply/delete, medido do mesmo jeito que propagacao.py (ssh date; ssh kubectl ...; ssh date). 10 repeticoes.
cd /root/lab-ebpf; . ./s.sh; P=$1
ALLOW='apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: calib-probe, namespace: bench}
spec:
  podSelector: {matchLabels: {app: nenhum}}
  policyTypes: [Ingress]
  ingress:
  - from: [{podSelector: {matchLabels: {app: probe}}}]
    ports: [{port: 8080, protocol: TCP}]'
for i in $(seq 1 10); do
  t0=$(cp_ "date +%s.%N"); echo "$ALLOW" | cp_ "kubectl apply -f - >/dev/null"; t1=$(cp_ "date +%s.%N")
  t2=$(cp_ "date +%s.%N"); cp_ "kubectl -n bench delete networkpolicy calib-probe --wait=false >/dev/null"; t3=$(cp_ "date +%s.%N")
  t4=$(cp_ "date +%s.%N"); t5=$(cp_ "date +%s.%N")
  echo "$P rep=$i apply_ms=$(echo "($t1-$t0)*1000" | bc) delete_ms=$(echo "($t3-$t2)*1000" | bc) ssh_date_ms=$(echo "($t5-$t4)*1000" | bc)"
  sleep 2
done >> raw/calibracao-prop.txt
