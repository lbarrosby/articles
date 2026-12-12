#!/bin/bash
# Etapa final revista (2026-12-12 04:30 UTC). A sessao B3 tambem pegou contencao (a partir de ~04:12 UTC, steal de 11 a 23 %).
# Espera a B3 terminar, cancela o resto do final2.sh, espera o host acalmar (load1 e load5 < 21 por 3 leituras, limite 60 min)
# e roda a sessao B4 completa na MESMA instalacao da B3 (sem reinstalar). Depois: calibracao, sem keep-alive (BK, AK).
set -u; cd /root/lab-ebpf; . ./s.sh
until grep -q "^=== B3 fim" log-final.txt; do sleep 5; done
pkill -f "^/bin/bash ./final2.sh"; pkill -f "^/bin/bash ./calibrar-prop.sh"; sleep 2
cp_ "kubectl -n bench delete networkpolicy --all >/dev/null 2>&1"
echo "=== final3 inicio $(date -u) load $(cat /proc/loadavg)"
ok=0; n=0
while [ $ok -lt 3 ] && [ $n -lt 60 ]; do
  read l1 l5 resto < /proc/loadavg
  if [ "$(echo "$l1 < 21 && $l5 < 21" | bc)" = "1" ]; then ok=$((ok+1)); else ok=0; fi
  n=$((n+1)); sleep 60
done
echo "=== host calmo? ok=$ok apos $n min; $(date -u) load $(cat /proc/loadavg)"
./versoes.sh B4
./rodar.sh B4 > log-B4.txt 2>&1; ./capturar-B.sh; mv term term-B4 2>/dev/null
echo "=== B4 fim $(date -u) load $(cat /proc/loadavg)"
./calibrar-prop.sh B
./rodar-ka0.sh BK > log-BK.txt 2>&1
echo "=== BK fim $(date -u) load $(cat /proc/loadavg)"
./instalar-A.sh > log-instalar-AK.txt 2>&1 && ./preparar-carga.sh >> log-instalar-AK.txt 2>&1 || { echo FALHA instA; exit 1; }
./versoes.sh AK; sleep 60
./rodar-ka0.sh AK > log-AK.txt 2>&1
echo "=== AK fim $(date -u) load $(cat /proc/loadavg)"
./calibrar-prop.sh A
echo "FINAL FIM $(date -u)"
