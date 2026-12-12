#!/bin/bash
# Diagnostic only: graceful rollout (probe-graceful) while sampling NAT endpoints and conntrack on the control-plane VM.
L=/opt/k8s-tested-lab; . $L/lab/labenv.sh
export OUT=$L/results-diag
scp -q $L/lab/diag-sampler.sh labuser@$CP_IP:/tmp/
diaghook() { labhook "$1"; if [ "$1" = pre ]; then ssh -n labuser@$CP_IP "sudo nohup bash /tmp/diag-sampler.sh /tmp/diag.log 120 >/dev/null 2>&1 &"; else scp -q labuser@$CP_IP:/tmp/diag.log "$RUN/diag-cp.log"; fi; }
export -f diaghook; export PRE_RUN_HOOK=diaghook POST_RUN_HOOK=diaghook
guard
env READINESS=http DELAY_SHUTDOWN=5 bash $L/kit/scenarios/rollout.sh diag-probe-graceful "$1"
