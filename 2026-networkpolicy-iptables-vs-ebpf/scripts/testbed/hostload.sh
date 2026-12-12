#!/bin/bash
# amostra a carga do host a cada 10 s (para ameacas a validade)
while :; do echo "$(date +%s) $(cat /proc/loadavg) | $(head -1 /proc/stat)" >> /root/lab-ebpf/raw/hostload.txt; sleep 10; done
