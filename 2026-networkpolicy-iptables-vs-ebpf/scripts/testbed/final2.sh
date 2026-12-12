#!/bin/bash
# Etapa final (2026-12-12). Motivo: a sessao B2 pegou um pico de contencao no host (steal de 15 a 30 % a partir de 02:17 UTC).
# Espera o host acalmar (load1 e load5 < 21 em 3 leituras seguidas, limite de 90 min), reinstala B e roda a sessao B3 completa,
# depois calibracao do harness e o experimento exploratorio sem keep-alive (BK, AK).
set -u; cd /root/lab-ebpf; . ./s.sh
echo "=== final inicio $(date -u) load $(cat /proc/loadavg)"
ok=0; n=0
while [ $ok -lt 3 ] && [ $n -lt 90 ]; do
  read l1 l5 resto < /proc/loadavg
  if [ "$(echo "$l1 < 21 && $l5 < 21" | bc)" = "1" ]; then ok=$((ok+1)); else ok=0; fi
  n=$((n+1)); sleep 60
done
echo "=== host calmo? ok=$ok apos $n min; $(date -u) load $(cat /proc/loadavg)"
./instalar-B.sh > log-instalar-B3.txt 2>&1 && ./preparar-carga.sh >> log-instalar-B3.txt 2>&1 || { echo FALHA instB3; exit 1; }
./versoes.sh B3; sleep 60
./rodar.sh B3 > log-B3.txt 2>&1; ./capturar-B.sh; mv term term-B3 2>/dev/null
echo "=== B3 fim $(date -u) load $(cat /proc/loadavg)"
./calibrar-prop.sh B
# extras (L7 e Tetragon) de novo, com o host calmo; as rodadas de 03:02 a 03:17 UTC (com contencao) ficam em raw/contended-*
mkdir -p raw/contended-extras; mv raw/B-l7 raw/B-tet raw/B-tet-*.txt raw/contended-extras/ 2>/dev/null; mv term raw/contended-extras/term 2>/dev/null; mv log-extras-B.txt log-extras-B-contended.txt
./extras-B.sh > log-extras-B.txt 2>&1; mv term term-extras 2>/dev/null
echo "=== extras fim $(date -u) load $(cat /proc/loadavg)"
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; kubectl delete tracingpolicy tcp-connect --ignore-not-found; helm uninstall tetragon -n kube-system --wait; kubectl -n bench delete ciliumnetworkpolicy --all; kubectl -n bench delete networkpolicy --all" >/dev/null 2>&1
sleep 60
./rodar-ka0.sh BK > log-BK.txt 2>&1
echo "=== BK fim $(date -u) load $(cat /proc/loadavg)"
./instalar-A.sh > log-instalar-AK.txt 2>&1 && ./preparar-carga.sh >> log-instalar-AK.txt 2>&1 || { echo FALHA instA; exit 1; }
./versoes.sh AK; sleep 60
./rodar-ka0.sh AK > log-AK.txt 2>&1
echo "=== AK fim $(date -u) load $(cat /proc/loadavg)"
./calibrar-prop.sh A
echo "FINAL FIM $(date -u)"
