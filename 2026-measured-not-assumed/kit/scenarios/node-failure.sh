#!/bin/bash
# Abrupt node failure. Usage: scenarios/node-failure.sh <condition-label> <rep>
# Required: TARGET_NODE (node to kill), FAIL_CMD (command that powers the node off abruptly),
#           RECOVER_CMD (command that powers it back on), PROBE_URL (must not route only via TARGET_NODE).
# Optional: TOL_S (per-pod tolerationSeconds; empty = cluster default), REPLICAS, MAX_WAIT_S (900).
D="$(cd "$(dirname "$0")/.." && pwd)"; . "$D/lib/common.sh"; . "$D/lib/manifests.sh"
: "${TARGET_NODE:?}" "${FAIL_CMD:?}" "${RECOVER_CMD:?}" "${MAX_WAIT_S:=900}"
REPLICAS=${REPLICAS:-4}; export PLACEMENT=spread
ensure_ns; new_run node-failure "$1" "$2"
mk_web > "$RUN/manifest.yaml"; K apply -f "$RUN/manifest.yaml" >/dev/null
wait_ready web "$REPLICAS" 180 || { ev "abort not_ready"; end_run; exit 1; }
sleep 3
ev "placement on_target=$(pods_on_node web "$TARGET_NODE") replicas=$REPLICAS"
K get pods -l app=web -o wide > "$RUN/pods-before.txt"
start_watchers web; start_probe; sleep "$PRE_S"
ev "fail_cmd_start"; eval "$FAIL_CMD" >> "$RUN/cmd.log" 2>&1; ev "fail_cmd_done rc=$?"
if wait_ready web "$REPLICAS" "$MAX_WAIT_S" "$TARGET_NODE"; then ev "recovered"; else ev "recover_timeout"; fi
sleep "$POST_S"; stop_probe
K get pods -l app=web -o wide > "$RUN/pods-after.txt"
ev "recover_cmd_start"; eval "$RECOVER_CMD" >> "$RUN/cmd.log" 2>&1
wait_node_ready "$TARGET_NODE" 600 && ev "node_back_ready" || ev "node_back_timeout"
stop_watchers; delete_app web; end_run
