#!/bin/bash
# Manifest generators. Parameters are environment variables, documented in README.md.
# web workload: agnhost netexec, answers /hostname with the pod name.
#  REPLICAS (4)  PLACEMENT spread|prefer:<node>  TOL_S (empty = cluster default, i.e. 300 s added by admission)
#  DELAY_SHUTDOWN (0)  STARTUP_DELAY (0)  READINESS none|http  NODEPORT (30080)  PDB_MAXUNAV (empty = no PDB)
#  ROLL (annotation value; changing it triggers a rollout)
mk_web() {
  local rep=${REPLICAS:-4} pl=${PLACEMENT:-spread} np=${NODEPORT:-30080} ds=${DELAY_SHUTDOWN:-0} sd=${STARTUP_DELAY:-0}
  cat <<Y
apiVersion: v1
kind: Service
metadata: {name: web, labels: {kit: k8s-tested}}
spec:
  type: NodePort
  selector: {app: web}
  ports: [{port: 80, targetPort: 8080, nodePort: $np}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: web, labels: {kit: k8s-tested}}
spec:
  replicas: $rep
  selector: {matchLabels: {app: web}}
  template:
    metadata:
      labels: {app: web}
      annotations: {k8s-tested/roll: "${ROLL:-0}"}
    spec:
      terminationGracePeriodSeconds: 30
Y
  if [ "$pl" = spread ]; then cat <<Y
      topologySpreadConstraints:
      - {maxSkew: 1, topologyKey: kubernetes.io/hostname, whenUnsatisfiable: ScheduleAnyway, labelSelector: {matchLabels: {app: web}}}
Y
  else cat <<Y
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
          - weight: 100
            preference: {matchExpressions: [{key: kubernetes.io/hostname, operator: In, values: ["${pl#prefer:}"]}]}
Y
  fi
  if [ -n "${TOL_S:-}" ]; then cat <<Y
      tolerations:
      - {key: node.kubernetes.io/not-ready, operator: Exists, effect: NoExecute, tolerationSeconds: $TOL_S}
      - {key: node.kubernetes.io/unreachable, operator: Exists, effect: NoExecute, tolerationSeconds: $TOL_S}
Y
  fi
  cat <<Y
      containers:
      - name: web
        image: ${IMAGE}
        command: ["sh", "-c", "sleep $sd; exec /agnhost netexec --http-port=8080 --delay-shutdown=$ds"]
        ports: [{containerPort: 8080}]
        resources: {requests: {cpu: 50m, memory: 32Mi}, limits: {memory: 64Mi}}
Y
  if [ "${READINESS:-http}" = http ]; then cat <<Y
        readinessProbe: {httpGet: {path: /readyz, port: 8080}, periodSeconds: 2, failureThreshold: 1, successThreshold: 1}
Y
  fi
  if [ -n "${PDB_MAXUNAV:-}" ]; then cat <<Y
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {name: web, labels: {kit: k8s-tested}}
spec:
  maxUnavailable: $PDB_MAXUNAV
  selector: {matchLabels: {app: web}}
Y
  fi
}

# hpa workload: the php-apache image of the Kubernetes HPA walkthrough (CPU-bound per request).
#  HPA_TARGET (50)  HPA_MAX (6)  CPU_REQ (200m)  CPU_LIM (500m)  NODEPORT (30081)
mk_hpa() {
  cat <<Y
apiVersion: v1
kind: Service
metadata: {name: php, labels: {kit: k8s-tested}}
spec:
  type: NodePort
  selector: {app: php}
  ports: [{port: 80, targetPort: 80, nodePort: ${NODEPORT:-30081}}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: php, labels: {kit: k8s-tested}}
spec:
  replicas: 1
  selector: {matchLabels: {app: php}}
  template:
    metadata: {labels: {app: php}}
    spec:
      containers:
      - name: php
        image: ${HPA_IMAGE:-registry.k8s.io/hpa-example}
        ports: [{containerPort: 80}]
        resources: {requests: {cpu: ${CPU_REQ:-200m}}, limits: {cpu: ${CPU_LIM:-500m}}}
        readinessProbe: $( [ "${HPA_READINESS:-tcp}" = http ] && echo '{httpGet: {path: /, port: 80}, periodSeconds: 2, failureThreshold: 3, timeoutSeconds: 5}' || echo '{tcpSocket: {port: 80}, periodSeconds: 2, failureThreshold: 3, timeoutSeconds: 5}' )
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: {name: php, labels: {kit: k8s-tested}}
spec:
  scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: php}
  minReplicas: 1
  maxReplicas: ${HPA_MAX:-6}
  metrics:
  - type: Resource
    resource: {name: cpu, target: {type: Utilization, averageUtilization: ${HPA_TARGET:-50}}}
Y
}
