# k8s-tested: a portable kit to measure what clients see when a Kubernetes cluster fails, drains, rolls out or scales

The kit measures four events on any conformant Kubernetes cluster (EKS, AKS, GKE, on-premise, K3s, kubeadm...)
using only the Kubernetes API (`kubectl`) and an external HTTP probe:

| Scenario | Script | What it does | What it measures |
|---|---|---|---|
| Abrupt node failure | `scenarios/node-failure.sh` | powers a node off with a command you provide (no drain) | time to node `NotReady`, to endpoint removal, to eviction, to full replica count elsewhere; every failed client request |
| Node drain | `scenarios/drain.sh` | `kubectl drain` of a node that holds all replicas | failed client requests, time with zero ready endpoints, drain duration |
| Rolling update | `scenarios/rollout.sh` | changes a pod-template annotation on a slow-starting server | failed client requests, rollout duration |
| HPA load step | `scenarios/hpa-step.sh` | applies a constant-rate load step to a CPU-bound server with an HPA | time until the metric crosses the target, until the HPA raises `desiredReplicas`, until new pods are Ready, until client latency settles; failed and slow requests |

Every scenario records, with one clock (the machine that runs the kit):
`events.log` (scenario milestones), `probe.csv` or `load.csv` (one line per request: scheduled time, latency,
result, backend pod), `watch-nodes.log`, `watch-pods.log`, `watch-eps.log` (and `watch-hpa.log`) produced by
`kubectl get -w`, and the manifest that was applied.

## Requirements

* `bash`, `kubectl` (any version supported by the cluster), GNU `date` (for `%N`), `awk`.
* The probe: `cd probe && CGO_ENABLED=0 go build -o probe .` (Go 1.22 or newer, standard library only).
* Images pulled from `registry.k8s.io`: `e2e-test-images/agnhost:2.56` (test server used by Kubernetes' own e2e
  tests) and `hpa-example` (the server of the official HPA walkthrough).
* A way for the probe to reach the test Service **without going only through the node you are going to kill**:
  a NodePort on a surviving node (default 30080/30081), a LoadBalancer, or an Ingress. Change the Service type in
  `lib/manifests.sh` if NodePort is not reachable in your environment.
* For the HPA scenario: a working `metrics.k8s.io` API (metrics-server).

### Permissions

| Scenario | Needs |
|---|---|
| rollout, hpa-step | namespace-scoped rights to create Deployments, Services, PDBs, HPAs and to read pods and EndpointSlices in `$NS` |
| drain | cluster rights to cordon/drain a node (`nodes` patch, `pods/eviction` create) |
| node-failure | read access to nodes, plus **outside Kubernetes** the right to power a machine off abruptly (cloud API or hypervisor) |
| tuned control plane (optional) | only possible where you control `kube-controller-manager` flags (self-managed clusters) |

Use a test cluster or a dedicated node pool. The node-failure scenario really powers a node off.

## Usage

```bash
export KUBECTL="kubectl --context my-test-cluster" NS=k8s-tested OUT=$PWD/results PROBE=$PWD/probe/probe
export PROBE_URL=http://<survivor-node-ip>:30080/hostname   # or the LoadBalancer/Ingress URL
export TARGET_NODE=<node-to-disrupt>

# abrupt node failure, cluster defaults, then with per-pod tolerationSeconds=10
export FAIL_CMD="<power off the VM of TARGET_NODE, without shutdown>" RECOVER_CMD="<power it on>"
scenarios/node-failure.sh default 1
TOL_S=10 scenarios/node-failure.sh tol10 1

# drain with and without a PodDisruptionBudget, with and without a graceful-shutdown delay
scenarios/drain.sh nopdb 1
PDB_MAXUNAV=1 DELAY_SHUTDOWN=5 scenarios/drain.sh pdb-graceful 1

# rolling update of a server that needs 10 s to start listening
READINESS=none scenarios/rollout.sh noprobe 1
READINESS=http DELAY_SHUTDOWN=5 scenarios/rollout.sh probe-graceful 1

# HPA step: 6 requests/s for 240 s against php-apache (CPU request 200m, limit 500m, target 50 %)
PROBE_URL=http://<node-ip>:30081/ STEP_RATE=6 STEP_S=240 scenarios/hpa-step.sh default 1
```

Examples of `FAIL_CMD` (check the documentation of your provider; these stop the machine without a graceful
OS shutdown where the API allows it): Proxmox `qm stop <vmid>`; libvirt `virsh destroy <dom>`;
AWS `aws ec2 stop-instances --force --instance-ids <id>`; Azure `az vm stop --skip-shutdown ...`;
GCP `gcloud compute instances stop <name>` (graceful by default, read the docs; `gcloud compute instances reset`
is an abrupt alternative). On managed node groups the platform may replace the node by itself: record that,
it is part of what the platform does.

Run each condition at least 10 times and interleave conditions (the lab plans in `../scripts/make-plans.py`
show one way: randomized blocks with a fixed seed).

### Parameters (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `REPLICAS` | 4 | replicas of the test server |
| `TOL_S` | empty | per-pod `tolerationSeconds` for `not-ready`/`unreachable` (empty = cluster default, 300 s) |
| `PDB_MAXUNAV` | empty | create a PDB with this `maxUnavailable` |
| `DELAY_SHUTDOWN` | 0 | seconds the server keeps serving after SIGTERM (it reports not-ready meanwhile) |
| `STARTUP_DELAY` | 0 (10 in rollout) | seconds before the server starts listening |
| `READINESS` | http | `http` = readiness probe on `/readyz` every 2 s; `none` = no readiness probe |
| `PROBE_RATE`, `PROBE_TIMEOUT` | 50, 1s | client request rate and per-request timeout |
| `PRE_S`, `POST_S` | 20, 20 | seconds of client traffic before the event and after recovery |
| `MAX_WAIT_S` | 900 | node-failure: give up waiting for recovery after this |
| `STEP_RATE`, `STEP_S`, `HPA_TARGET`, `HPA_MAX`, `CPU_REQ`, `CPU_LIM` | 12, 300, 50, 6, 200m, 500m | HPA scenario |
| `HPA_READINESS` | tcp | HPA scenario readiness probe: `tcp` (TCP connect) or `http` (GET on the CPU-heavy page itself; makes saturated pods unready and hides their CPU from the HPA) |
| `MIN_POD_AGE` | 0 | HPA scenario: seconds the first pod must have run before the step (the HPA's CPU initialization period is 5 min) |
| `PRE_RUN_HOOK`, `POST_RUN_HOOK` | empty | commands run at the start/end of every run (e.g. record host load) |

## Interpreting the results

`analyze/analyze.py <results-dir>` (Python 3 standard library only) turns every run into one row of
`runs.csv` (in the directory given by `K8S_TESTED_OUT`, default `../data/derived`) and prints the medians per
scenario and condition. Set `K8S_TESTED_TARGET=<node>` to the name of the disrupted node. Key columns:

* `notready_s`: seconds from the power-off until the node is reported not Ready. Bounded below by
  `node-monitor-grace-period` (50 s since Kubernetes 1.32).
* `ep_removed_s`: until no endpoint on the dead node is marked ready. **This is when client errors should stop.**
  Errors after that point (`err_last_s` > `ep_removed_s`) are not explained by Kubernetes' detection delay.
* `evict_s`: until the pods on the dead node are marked for deletion. Bounded below by
  `notready_s + tolerationSeconds`.
* `restored_s`: until the full replica count is Ready on other nodes, i.e. capacity is back.
* `err_n`: client requests that failed (timeouts, refused or reset connections, non-200 answers).

The probe opens a new TCP connection per request by default (`-keepalive=false`), so every request is balanced
independently by the Service proxy. Clients that keep connections open, retry, or use a mesh will see different
numbers; run the probe in the mode that matches your clients.

## What the kit does not do

It does not change control-plane flags, does not install agents on nodes and does not inject network faults.
It measures one Deployment behind one Service; real applications with state, connection pools and retries
need their own client. Results from a small lab do not transfer as absolute numbers to another cluster: run the
kit there.
