#!/bin/bash
# Node drain (planned maintenance). Usage: scenarios/drain.sh <condition-label> <rep>
# All replicas are first placed on TARGET_NODE (soft affinity), which is the worst case and is
# also the state a cluster is left in after a node failure, because Kubernetes does not rebalance.
# Optional: PDB_MAXUNAV (empty = no PodDisruptionBudget), DELAY_SHUTDOWN (s, server keeps serving after SIGTERM).
D="$(cd "$(dirname "$0")/.." && pwd)"; . "$D/lib/common.sh"; . "$D/lib/manifests.sh"
: "${TARGET_NODE:?}"
REPLICAS=${REPLICAS:-4}; export PLACEMENT="prefer:$TARGET_NODE"
ensure_ns; new_run drain "$1" "$2"
mk_web > "$RUN/manifest.yaml"; K apply -f "$RUN/manifest.yaml" >/dev/null
wait_ready web "$REPLICAS" 180 || { ev "abort not_ready"; end_run; exit 1; }
sleep 3; ev "placement on_target=$(pods_on_node web "$TARGET_NODE") replicas=$REPLICAS"
start_watchers web; start_probe; sleep "$PRE_S"
ev "drain_start"
$KUBECTL drain "$TARGET_NODE" --ignore-daemonsets --delete-emptydir-data --timeout=600s > "$RUN/drain.log" 2>&1
ev "drain_done rc=$?"
wait_ready web "$REPLICAS" 300 "$TARGET_NODE" && ev "recovered" || ev "recover_timeout"
sleep "$POST_S"; stop_probe; stop_watchers
$KUBECTL uncordon "$TARGET_NODE" >/dev/null; delete_app web; end_run
