#!/bin/bash
cd /root/lab-ebpf; . ./s.sh; mkdir -p term
cp_ "kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status --brief; kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status | head -25" > term/B-cilium-status.txt
cp_ "kubectl get nodes -o wide; kubectl -n kube-system get pods -o wide" > term/B-pods.txt
cp_ "kubectl -n bench exec cli -- fortio load -qps 500 -c 8 -t 15s http://srv:8080/echo 2>&1 | tail -22" > term/B-fortio.txt
