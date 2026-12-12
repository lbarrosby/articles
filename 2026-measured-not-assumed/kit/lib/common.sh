#!/bin/bash
# Shared helpers for the k8s-tested scenarios. Requires: bash, kubectl, date with %N, awk.
# Everything is done through the Kubernetes API with kubectl; no agent is installed on nodes.
set -u
: "${KUBECTL:=kubectl}"            # kubectl command (may include --kubeconfig/--context)
: "${NS:=k8s-tested}"              # namespace created and used by the kit
: "${OUT:=./results}"              # results directory
: "${PROBE:=probe}"                # path to the probe binary (kit/probe)
: "${PROBE_URL:=}"                 # URL through which the probe reaches the test Service
: "${PROBE_RATE:=50}"              # requests per second
: "${PROBE_TIMEOUT:=1s}"           # per-request timeout
: "${PRE_S:=20}"                   # seconds of probe traffic before the event
: "${POST_S:=20}"                  # seconds of probe traffic after recovery
: "${IMAGE:=registry.k8s.io/e2e-test-images/agnhost:2.56}"
: "${PRE_RUN_HOOK:=}"              # optional command run at start of each run (gets $RUN)
: "${POST_RUN_HOOK:=}"             # optional command run at end of each run (gets $RUN)
K() { $KUBECTL -n "$NS" "$@"; }
now() { date +%s.%N; }
ev() { echo "$(now) $*" >> "$RUN/events.log"; }
ts() { while IFS= read -r l; do printf '%s %s\n' "$(date +%s.%N)" "$l"; done; }

new_run() { # new_run <scenario> <condition> <rep>
  RUN="$OUT/$1/$2/rep$(printf %02d "$3")"; mkdir -p "$RUN"; : > "$RUN/events.log"
  ev "run_start scenario=$1 cond=$2 rep=$3"
  [ -n "$PRE_RUN_HOOK" ] && eval "$PRE_RUN_HOOK" pre
  return 0
}
end_run() { [ -n "$POST_RUN_HOOK" ] && eval "$POST_RUN_HOOK" post; ev "run_end"; }

ensure_ns() { $KUBECTL get ns "$NS" >/dev/null 2>&1 || $KUBECTL create ns "$NS" >/dev/null; }

WATCH_PIDS=""
start_watchers() { # start_watchers <app-label> [hpa]
  local app=$1
  ( $KUBECTL get nodes -w --output-watch-events --no-headers \
      -o custom-columns='EV:.type,NAME:.object.metadata.name,READY:.object.status.conditions[?(@.type=="Ready")].status,TAINTS:.object.spec.taints[*].key,EFFECTS:.object.spec.taints[*].effect' \
      2>>"$RUN/watch.err" | ts > "$RUN/watch-nodes.log" ) & WATCH_PIDS="$WATCH_PIDS $!"
  ( K get pods -l app="$app" -w --output-watch-events --no-headers \
      -o custom-columns='EV:.type,NAME:.object.metadata.name,NODE:.object.spec.nodeName,PHASE:.object.status.phase,READY:.object.status.conditions[?(@.type=="Ready")].status,DEL:.object.metadata.deletionTimestamp' \
      2>>"$RUN/watch.err" | ts > "$RUN/watch-pods.log" ) & WATCH_PIDS="$WATCH_PIDS $!"
  ( K get endpointslices -l kubernetes.io/service-name="$app" -w --output-watch-events --no-headers \
      -o custom-columns='EV:.type,NAME:.object.metadata.name,ADDR:.object.endpoints[*].addresses[0],NODE:.object.endpoints[*].nodeName,READY:.object.endpoints[*].conditions.ready,SERVING:.object.endpoints[*].conditions.serving,TERM:.object.endpoints[*].conditions.terminating' \
      2>>"$RUN/watch.err" | ts > "$RUN/watch-eps.log" ) & WATCH_PIDS="$WATCH_PIDS $!"
  if [ "${2:-}" = hpa ]; then
    ( K get hpa "$app" -w --no-headers \
        -o custom-columns='NAME:.metadata.name,CUR:.status.currentReplicas,DES:.status.desiredReplicas,CPU:.status.currentMetrics[0].resource.current.averageUtilization,LAST:.status.lastScaleTime' \
        2>>"$RUN/watch.err" | ts > "$RUN/watch-hpa.log" ) & WATCH_PIDS="$WATCH_PIDS $!"
  fi
  sleep 2
}
stop_watchers() { for p in $WATCH_PIDS; do pkill -P "$p" 2>/dev/null; kill "$p" 2>/dev/null; done; WATCH_PIDS=""; wait 2>/dev/null; }

PROBE_PID=""
start_probe() { # start_probe [rate] [timeout] [file]
  "$PROBE" -url "$PROBE_URL" -rate "${1:-$PROBE_RATE}" -timeout "${2:-$PROBE_TIMEOUT}" -out "$RUN/${3:-probe.csv}" 2>>"$RUN/probe.err" &
  PROBE_PID=$!; ev "probe_start rate=${1:-$PROBE_RATE} timeout=${2:-$PROBE_TIMEOUT} url=$PROBE_URL"
}
stop_probe() { [ -n "$PROBE_PID" ] && kill -TERM "$PROBE_PID" 2>/dev/null && wait "$PROBE_PID" 2>/dev/null; PROBE_PID=""; ev "probe_stop"; }

# count pods of app that are Ready=True, not being deleted, optionally excluding a node
ready_count() { # ready_count <app> [exclude-node]
  K get pods -l app="$1" -o jsonpath='{range .items[*]}{.spec.nodeName}{" "}{.metadata.deletionTimestamp}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}{end}' 2>/dev/null |
    awk -v x="${2:-}" 'NF==2 && $2=="True" && $1!=x {n++} END{print n+0}'
}
pods_on_node() { K get pods -l app="$1" --field-selector spec.nodeName="$2" --no-headers 2>/dev/null | wc -l | tr -d ' '; }
wait_ready() { # wait_ready <app> <n> <timeout_s> [exclude-node]; returns 0 when reached
  local t=0; while [ "$t" -lt "$3" ]; do [ "$(ready_count "$1" "${4:-}")" -ge "$2" ] && return 0; sleep 1; t=$((t+1)); done; return 1
}
node_ready() { $KUBECTL get node "$1" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null; }
wait_node_ready() { local t=0; while [ "$t" -lt "$2" ]; do [ "$(node_ready "$1")" = True ] && return 0; sleep 2; t=$((t+2)); done; return 1; }
delete_app() { K delete deploy,svc,pdb,hpa -l kit=k8s-tested --wait=true --timeout=180s >/dev/null 2>&1; K delete pods -l app="$1" --wait=true --timeout=120s >/dev/null 2>&1 || K delete pods -l app="$1" --force --grace-period=0 >/dev/null 2>&1; true; }
