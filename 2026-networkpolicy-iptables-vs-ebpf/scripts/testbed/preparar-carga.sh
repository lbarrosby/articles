#!/bin/bash
# aplica a carga (workload.yaml + probe.yaml), espera ficar pronta e copia sonda.py para o cp
# (correcao: propagacao.py le /tmp/sonda.py no cp, que some a cada reboot/reinstalacao)
set -eu; cd /root/lab-ebpf; . ./s.sh
cat workload.yaml | cp_ "kubectl apply -f - >/dev/null"
cat probe.yaml | cp_ "kubectl apply -f - >/dev/null"
cat sonda.py | cp_ "cat > /tmp/sonda.py"
cp_ "kubectl -n bench rollout status deploy/srv --timeout=300s >/dev/null; kubectl -n bench wait --for=condition=Ready pod/cli pod/probe pod/probe2 --timeout=300s >/dev/null; kubectl wait --for=condition=Ready pods --all -A --timeout=300s >/dev/null"
cp_ "kubectl -n bench exec cli -- fortio curl -quiet http://srv:8080/echo >/dev/null 2>&1 && echo carga-ok"
cp_ "kubectl -n bench exec probe2 -- python3 -c \"import urllib.request;print(urllib.request.urlopen('http://srv:8080/echo',timeout=2).status)\""
