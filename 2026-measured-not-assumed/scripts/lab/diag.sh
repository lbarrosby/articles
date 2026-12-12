#!/bin/bash
# Diagnostic runs (not part of the measured campaign): node failure with tol10 while sampling kube-proxy's
# iptables endpoints and conntrack on the control-plane VM. Usage: diag.sh <rep> [extra VAR=value ...]
L=/opt/k8s-tested-lab; . $L/lab/labenv.sh
export OUT=$L/results-diag
scp -q $L/lab/diag-sampler.sh $L/lab/diag-flush.sh labuser@$CP_IP:/tmp/
diaghook() { labhook "$1"; if [ "$1" = pre ]; then ssh -n labuser@$CP_IP "sudo nohup bash /tmp/diag-sampler.sh /tmp/diag.log 200 >/dev/null 2>&1 & if [ -n \"${FLUSH:-}\" ]; then sudo nohup bash /tmp/diag-flush.sh /tmp/flush.log 200 >/dev/null 2>&1 & fi"; else scp -q labuser@$CP_IP:/tmp/diag.log "$RUN/diag-cp.log"; scp -q labuser@$CP_IP:/tmp/flush.log "$RUN/flush-cp.log" 2>/dev/null; fi; }
export -f diaghook; export PRE_RUN_HOOK=diaghook POST_RUN_HOOK=diaghook
guard
rep=$1; shift; COND=${COND:-diag-tol10}
env TOL_S=10 "$@" bash $L/kit/scenarios/node-failure.sh "$COND" "$rep"
