#!/bin/bash
# Rolling update of a slow-starting server. Usage: scenarios/rollout.sh <condition-label> <rep>
# Optional: STARTUP_DELAY (s before the server listens; default 10), READINESS none|http,
#           DELAY_SHUTDOWN (s), REPLICAS (4). Deployment strategy is the default (25% surge/unavailable).
D="$(cd "$(dirname "$0")/.." && pwd)"; . "$D/lib/common.sh"; . "$D/lib/manifests.sh"
REPLICAS=${REPLICAS:-4}; export PLACEMENT=spread STARTUP_DELAY=${STARTUP_DELAY:-10}
ensure_ns; new_run rollout "$1" "$2"
ROLL=0 mk_web > "$RUN/manifest.yaml"; K apply -f "$RUN/manifest.yaml" >/dev/null
wait_ready web "$REPLICAS" 180 || { ev "abort not_ready"; end_run; exit 1; }
K rollout status deploy/web --timeout=180s >/dev/null; sleep $((STARTUP_DELAY + 5))
start_watchers web; start_probe; sleep "$PRE_S"
ev "rollout_start"
K patch deploy web --type merge -p "{\"spec\":{\"template\":{\"metadata\":{\"annotations\":{\"k8s-tested/roll\":\"$(date +%s)\"}}}}}" >/dev/null
K rollout status deploy/web --timeout=600s > "$RUN/rollout.log" 2>&1; ev "rollout_done rc=$?"
sleep $((STARTUP_DELAY + POST_S)); stop_probe; stop_watchers
delete_app web; end_run
