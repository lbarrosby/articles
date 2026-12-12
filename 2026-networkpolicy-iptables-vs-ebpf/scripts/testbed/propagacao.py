import subprocess, sys, time, json, os, csv
S = ["ssh","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","LogLevel=ERROR"]
CP = "lab@192.0.2.11"
cfg, reps = sys.argv[1], int(sys.argv[2])
ALLOW = """apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: allow-probe, namespace: bench}
spec:
  podSelector: {matchLabels: {app: srv}}
  policyTypes: [Ingress]
  ingress:
  - from: [{podSelector: {matchLabels: {app: probe}}}]
    ports: [{port: 8080, protocol: TCP}]"""
def sh(c, inp=None): return subprocess.run(S+[CP, c], input=inp, capture_output=True, text=True).stdout
def medir(acao, alvo):
    p = subprocess.Popen(S+[CP, "kubectl -n bench exec -i probe2 -- python3 - 25 < /tmp/sonda.py"], stdout=subprocess.PIPE, text=True)
    time.sleep(4)
    t_apply = float(sh("date +%s.%N").strip())
    if acao == "allow": sh("kubectl apply -f -", ALLOW)
    else: sh("kubectl -n bench delete networkpolicy allow-probe --wait=false")
    out, _ = p.communicate()
    pts = [(float(a), int(b)) for a, b in (l.split() for l in out.splitlines() if len(l.split()) == 2)]
    depois = [t for t, ok in pts if t >= t_apply and ok == alvo]
    # primeiro instante a partir do qual o estado-alvo se mantem por 1 s
    est = None
    for t, ok in pts:
        if t < t_apply: continue
        janela = [o for tt, o in pts if t <= tt <= t + 1.0]
        if janela and all(o == alvo for o in janela): est = t; break
    return (round((est - t_apply) * 1000, 1) if est else None), pts, t_apply
os.makedirs(f"/root/lab-ebpf/raw/{cfg}", exist_ok=True); rows = []
for r in range(1, reps + 1):
    for acao, alvo in (("allow", 1), ("revoke", 0)):
        ms, pts, t_apply = medir(acao, alvo)
        json.dump(pts, open(f"/root/lab-ebpf/raw/{cfg}/prop-{acao}-{r}.json", "w"))
        json.dump(dict(t_apply=t_apply, propagacao_ms=ms, host_load1=float(open("/proc/loadavg").read().split()[0])), open(f"/root/lab-ebpf/raw/{cfg}/prop-{acao}-{r}.meta.json", "w"))
        row = dict(config=cfg, acao=acao, rep=r, propagacao_ms=ms); rows.append(row); print(json.dumps(row), flush=True)
        time.sleep(3)
f = "/root/lab-ebpf/propagacao.csv"; novo = not os.path.exists(f)
with open(f, "a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    if novo: w.writeheader()
    w.writerows(rows)
