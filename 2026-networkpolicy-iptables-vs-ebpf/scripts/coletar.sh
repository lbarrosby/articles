#!/bin/bash
# copia os dados do host do laboratorio para data/raw (rode no Mac). Uso: scripts/coletar.sh [host-ssh]
set -eu; H=${1:-pve-host}; D="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$D/data/raw/logs" "$D/scripts/testbed"
rsync -a -e "ssh -o BatchMode=yes" "$H:/root/lab-ebpf/raw/" "$D/data/raw/"
rsync -a -e "ssh -o BatchMode=yes" "$H:/root/lab-ebpf/resultados.csv" "$H:/root/lab-ebpf/resultados-v2.csv" "$H:/root/lab-ebpf/propagacao.csv" "$D/data/raw/" 2>/dev/null || true
rsync -a -e "ssh -o BatchMode=yes" --include='log-*.txt' --include='term*/' --include='term*/*' --exclude='*' "$H:/root/lab-ebpf/" "$D/data/raw/logs/"
rsync -a -e "ssh -o BatchMode=yes" --include='*.sh' --include='*.py' --include='*.yaml' --include='rodar.sh.orig-2026-11-29' --exclude='*' "$H:/root/lab-ebpf/" "$D/scripts/testbed/"
