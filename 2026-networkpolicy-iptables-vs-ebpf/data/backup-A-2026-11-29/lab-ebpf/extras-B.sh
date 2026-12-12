#!/bin/bash
# Configuracoes extras no cluster Cilium: L7 (Envoy) e Tetragon
set -u; cd /root/lab-ebpf; . ./s.sh; REPS=${REPS:-5}; DUR=${DUR:-30s}; mkdir -p term
cat > /tmp/l7.yaml <<'Y'
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata: {name: l7-echo, namespace: bench}
spec:
  endpointSelector: {matchLabels: {app: srv}}
  ingress:
  - fromEndpoints: [{matchLabels: {app: cli}}, {matchLabels: {app: probe}}]
    toPorts:
    - ports: [{port: "8080", protocol: TCP}]
      rules:
        http: [{method: GET, path: "/echo.*"}]
Y
cat /tmp/l7.yaml | cp_ "kubectl apply -f -"; sleep 30
cp_ "kubectl -n bench exec cli -- fortio curl -X POST http://srv:8080/echo 2>&1 | grep -E 'HTTP/1.1|Access denied' | head -2; echo '---'; kubectl -n bench exec cli -- fortio curl http://srv:8080/echo 2>&1 | grep 'HTTP/1.1' | head -1" > term/B-l7-curl.txt
cp_ "kubectl -n bench exec cli -- fortio load -qps 500 -c 8 -t 15s http://srv:8080/echo 2>&1 | tail -22" > term/B-l7-fortio.txt
python3 bench.py B-l7 $REPS $DUR
cp_ "kubectl -n bench delete ciliumnetworkpolicy l7-echo"; sleep 20
# Tetragon
cp_ "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; helm install tetragon cilium/tetragon -n kube-system --wait --timeout 10m >/dev/null; kubectl -n kube-system get pods -l app.kubernetes.io/name=tetragon -o wide"
cat > /tmp/tp.yaml <<'Y'
apiVersion: cilium.io/v1alpha1
kind: TracingPolicy
metadata: {name: tcp-connect}
spec:
  kprobes:
  - call: tcp_connect
    syscall: false
    args: [{index: 0, type: sock}]
  - call: tcp_close
    syscall: false
    args: [{index: 0, type: sock}]
Y
cat /tmp/tp.yaml | cp_ "kubectl apply -f -"; sleep 30
cp_ "kubectl -n kube-system exec ds/tetragon -c tetragon -- tetra getevents -o compact --timeout 5s 2>/dev/null | head -12" > term/B-tetragon-events.txt
for h in cp_ w1_; do $h "curl -s localhost:2112/metrics 2>/dev/null | grep -E '^tetragon_events_total'"; done > raw/B-tet-metricas-ini.txt; date +%s > raw/B-tet-t-ini.txt
python3 bench.py B-tet $REPS $DUR
date +%s > raw/B-tet-t-fim.txt
for h in cp_ w1_; do $h "curl -s localhost:2112/metrics 2>/dev/null | grep -E '^tetragon_events_total' | head -20"; done > raw/B-tet-metricas-fim.txt
cp_ "kubectl top pods -n kube-system --no-headers" > raw/B-tet-top.txt
echo "FIM extras $(date -u)"
