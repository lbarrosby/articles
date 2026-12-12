import sys
n = int(sys.argv[1]); out = []
out.append("""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: allow-cli, namespace: bench, labels: {lab: np}}
spec:
  podSelector: {matchLabels: {app: srv}}
  policyTypes: [Ingress]
  ingress:
  - from: [{podSelector: {matchLabels: {app: cli}}}]
    ports: [{port: 8080, protocol: TCP}]""")
for i in range(1, n):
    out.append(f"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {{name: np-{i:04d}, namespace: bench, labels: {{lab: np}}}}
spec:
  podSelector: {{matchLabels: {{app: srv}}}}
  policyTypes: [Ingress]
  ingress:
  - from: [{{podSelector: {{matchLabels: {{role: cli-{i:04d}}}}}}}]
    ports: [{{port: {8000 + (i % 900)}, protocol: TCP}}]""")
print("\n---\n".join(out))
