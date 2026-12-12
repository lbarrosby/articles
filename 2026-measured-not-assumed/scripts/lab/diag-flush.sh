#!/bin/bash
# Diagnostic only, runs ON the control-plane VM: as soon as kube-proxy no longer programs any worker-node endpoint
# for the web Service, delete the conntrack entries whose reply source is a worker pod IP, and log what was deleted.
# Usage: sudo bash diag-flush.sh <outfile> <seconds>
end=$(( $(date +%s) + $2 ))
ips=""
exec > "$1" 2>&1
while [ "$(date +%s)" -lt "$end" ]; do
  eps=$(iptables-save -t nat 2>/dev/null | grep -o 'k8s-tested/web -> [0-9.:]*' | awk '{print $3}' | cut -d: -f1 | sort -u)
  w=$(printf '%s\n' "$eps" | grep '^10\.42\.1\.')
  if [ -n "$w" ]; then ips=$(printf '%s\n%s\n' "$ips" "$w" | grep . | sort -u); fi
  if [ -n "$ips" ] && [ -z "$w" ]; then
    echo "$(date +%s.%N) worker endpoints gone; flushing for: $(echo $ips)"
    for ip in $ips; do echo "$(date +%s.%N) $ip $(conntrack -D -p tcp --orig-port-dst 30080 --reply-src $ip 2>&1 | tail -1)"; done
    exit 0
  fi
  sleep 0.2
done
