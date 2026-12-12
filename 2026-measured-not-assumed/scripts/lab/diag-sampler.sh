#!/bin/bash
# Runs ON the control-plane VM during diagnostic runs: every 0.5 s records which endpoints of the web Service
# are programmed in kube-proxy's iptables NAT rules and how many conntrack entries point at worker pod IPs.
# Usage: sudo bash diag-sampler.sh <outfile> <seconds>
end=$(( $(date +%s) + $2 ))
while [ "$(date +%s)" -lt "$end" ]; do
  t=$(date +%s.%N)
  eps=$(iptables-save -t nat 2>/dev/null | grep -o 'k8s-tested/web -> [0-9.:]*' | awk '{print $3}' | sort -u | tr '\n' ',')
  ct=$(conntrack -L -p tcp --orig-port-dst 30080 2>/dev/null)
  w1_unrep=$(printf '%s\n' "$ct" | grep -c 'UNREPLIED.*src=10.42.1\.')
  w1_all=$(printf '%s\n' "$ct" | grep -c 'src=10.42.1\.')
  tot=$(printf '%s\n' "$ct" | grep -c tcp)
  # unreplied entries towards worker pods whose timeout was (re)set in the last 5 s: after the worker endpoints are
  # gone from the NAT rules, only a new SYN that matches the old tuple can refresh them
  fresh=$(printf '%s\n' "$ct" | grep 'UNREPLIED.*src=10.42.1\.' | awk '$3>=115' | wc -l)
  byip=$(printf '%s\n' "$ct" | grep UNREPLIED | grep -o 'UNREPLIED\] src=[0-9.]*' | awk -F= '{print $2}' | sort | uniq -c | awk '{printf "%s:%s,", $2, $1}')
  echo "$t unrep_by_ip=$byip eps=$eps ct_total=$tot ct_w1=$w1_all ct_w1_unreplied=$w1_unrep ct_w1_unreplied_fresh=$fresh"
  sleep 0.5
done > "$1"
