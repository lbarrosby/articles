#!/bin/bash
# HPA reaction to a step in offered load. Usage: scenarios/hpa-step.sh <condition-label> <rep>
# Required: PROBE_URL pointing at the php Service (NodePort 30081 by default).
# Optional: STEP_RATE (req/s during the step, 12), STEP_S (seconds of load, 300), HPA_TARGET (50), HPA_MAX (6),
#           LOAD_TIMEOUT (5s), MIN_POD_AGE (0: seconds the first pod must have run before the step),
#           HPA_READINESS (tcp: TCP readiness probe; http: HTTP GET on the CPU-heavy page itself).
#           The load generator itself records the latency of every request (load.csv).
D="$(cd "$(dirname "$0")/.." && pwd)"; . "$D/lib/common.sh"; . "$D/lib/manifests.sh"
: "${STEP_RATE:=12}" "${STEP_S:=300}" "${LOAD_TIMEOUT:=5s}"
ensure_ns; new_run hpa-step "$1" "$2"
mk_hpa > "$RUN/manifest.yaml"; K apply -f "$RUN/manifest.yaml" >/dev/null
wait_ready php 1 180 || { ev "abort not_ready"; end_run; exit 1; }
# wait until the HPA has a metric and is at 1 replica
for i in $(seq 1 90); do c=$(K get hpa php -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization}' 2>/dev/null); [ -n "$c" ] && break; sleep 2; done
ev "hpa_has_metric cpu=$c"
if [ "${MIN_POD_AGE:-0}" -gt 0 ]; then
  ct=$(K get pods -l app=php -o jsonpath='{.items[0].metadata.creationTimestamp}')
  w=$(( $(date -d "$ct" +%s) + MIN_POD_AGE - $(date +%s) ))
  [ "$w" -gt 0 ] && { ev "age_wait s=$w"; sleep "$w"; }
fi
start_watchers php hpa
( while true; do printf '%s ' "$(now)"; K get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/$NS/pods?labelSelector=app%3Dphp" 2>/dev/null | tr -d '\n '; echo; sleep 2; done > "$RUN/metrics-poll.log" ) & MPID=$!
start_probe "$STEP_RATE" "$LOAD_TIMEOUT" load.csv; LPID=$PROBE_PID
ev "step_start rate=$STEP_RATE"
sleep "$STEP_S"
kill -TERM "$LPID"; wait "$LPID" 2>/dev/null; ev "step_end"
sleep 10; kill "$MPID" 2>/dev/null; stop_watchers
delete_app php; end_run
