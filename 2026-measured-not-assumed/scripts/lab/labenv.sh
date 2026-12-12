#!/bin/bash
# Lab-specific settings (Proxmox host orchestrates; VMs: cp=VM VMID, w1=VM VMID). Sourced by campaign.sh.
L=/opt/k8s-tested-lab
export KUBECTL="$L/bin/kubectl --kubeconfig $L/kubeconfig" PROBE=$L/bin/probe OUT=$L/results
export CP_IP=192.0.2.11 W1_IP=192.0.2.12 TARGET_NODE=node-w1
export PROBE_URL=http://$CP_IP:30080/hostname
export FAIL_CMD="qm stop VMID_W1" RECOVER_CMD="qm start VMID_W1"
labhook() { # records host load, host memory and VM /proc/stat (for steal) at start/end of each run
  local w1; w1=$(ssh -n -o BatchMode=yes -o ConnectTimeout=3 labuser@$W1_IP 'head -1 /proc/stat; cat /proc/uptime' 2>/dev/null | tr '\n' ' ')
  echo "$1 t=$(date +%s.%N) host_loadavg=$(cut -d' ' -f1-3 /proc/loadavg | tr ' ' /) host_memavail_kb=$(awk '/MemAvailable/{print $2}' /proc/meminfo) cp=[$(ssh -n -o BatchMode=yes -o ConnectTimeout=3 labuser@$CP_IP 'head -1 /proc/stat; cat /proc/uptime' 2>/dev/null | tr '\n' ' ')] w1=[$w1]" >> "$RUN/host.txt"
}
export -f labhook
export PRE_RUN_HOOK=labhook POST_RUN_HOOK=labhook
guard() { # stop everything if the host gets short of memory or thin pool space; wait out backup windows
  local avail pool m
  avail=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); pool=$(lvs --noheadings -o data_percent pve/data | tr -d ' ')
  echo "$(date -u +%FT%TZ) guard avail_gb=$avail pool=$pool load=$(cut -d' ' -f1 /proc/loadavg)" >> $L/guard.log
  if [ "$avail" -le 12 ] || awk -v p="$pool" 'BEGIN{exit !(p>=94)}'; then
    echo "$(date -u +%FT%TZ) GUARD TRIP: stopping VMs" >> $L/guard.log; qm stop VMID_W1; qm shutdown VMID_CP --timeout 60 || qm stop VMID_CP; exit 3; fi
  while :; do m=$(( 10#$(date -u +%H) * 60 + 10#$(date -u +%M) ))
    if { [ $m -ge 260 ] && [ $m -lt 305 ]; } || { [ $m -ge 320 ] && [ $m -lt 395 ]; }; then echo "$(date -u +%FT%TZ) backup window wait" >> $L/guard.log; sleep 300; else break; fi; done
}
