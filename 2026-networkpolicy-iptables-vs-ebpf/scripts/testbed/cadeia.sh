#!/bin/bash
# cadeia de sessoes intercaladas de 2026-12-11/12: (A2 ja rodou) -> B -> A3 -> B2 (+extras)
# uso: cadeia.sh ETAPA...   etapas: runB instA runA3 instB runB2 extras
set -u; cd /root/lab-ebpf
for e in "$@"; do
  echo "=== $e inicio $(date -u) load $(cat /proc/loadavg)"
  case $e in
    runB)  ./versoes.sh B;  sleep 60; ./rodar.sh B  > log-B.txt 2>&1;  ./capturar-B.sh; mv term term-B 2>/dev/null;;
    instA) ./instalar-A.sh > log-instalar-A3.txt 2>&1 && ./preparar-carga.sh >> log-instalar-A3.txt 2>&1 || { echo FALHA $e; exit 1; };;
    runA3) ./versoes.sh A3; sleep 60; ./rodar.sh A3 > log-A3.txt 2>&1;;
    instB) ./instalar-B.sh > log-instalar-B2.txt 2>&1 && ./preparar-carga.sh >> log-instalar-B2.txt 2>&1 || { echo FALHA $e; exit 1; };;
    runB2) ./versoes.sh B2; sleep 60; ./rodar.sh B2 > log-B2.txt 2>&1; ./capturar-B.sh; mv term term-B2 2>/dev/null;;
    extras) ./extras-B.sh > log-extras-B.txt 2>&1;;
  esac
  echo "=== $e fim $(date -u) load $(cat /proc/loadavg)"
done
echo "CADEIA FIM $(date -u)"
