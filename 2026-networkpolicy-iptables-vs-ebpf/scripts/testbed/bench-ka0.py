# Variante de bench.py para o experimento exploratorio sem keep-alive (2026-12-12):
# so a carga de taxa fixa, 200 req/s, 8 conexoes, uma conexao TCP por requisicao.
import json, subprocess, sys, time, os, csv, statistics
S = ["ssh","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","LogLevel=ERROR"]
CP, W1 = "lab@192.0.2.11", "lab@192.0.2.12"
def sh(host, cmd, inp=None, check=True):
    r = subprocess.run(S+[host, cmd], input=inp, capture_output=True, text=True)
    if check and r.returncode: raise SystemExit(f"falhou: {cmd}\n{r.stderr[-800:]}")
    return r.stdout
def cpustat(host):
    v = [int(x) for x in sh(host, "head -1 /proc/stat").split()[1:]]
    idle = v[3] + v[4]; return sum(v[:8]), idle, v[7]
def busy(a, b): return 100.0 * (1 - (b[1]-a[1]) / max(1, (b[0]-a[0])))
def steal(a, b): return 100.0 * (b[2]-a[2]) / max(1, (b[0]-a[0]))
def hostload(): return float(open("/proc/loadavg").read().split()[0])
def memused(host):
    l = sh(host, "free -m").splitlines()[1].split(); return int(l[2])
def top_pods():
    out = sh(CP, "kubectl top pods -A --no-headers 2>/dev/null", check=False)
    return {f"{l.split()[0]}/{l.split()[1]}": (l.split()[2], l.split()[3]) for l in out.splitlines() if l.strip()}
cfg, reps, dur = sys.argv[1], int(sys.argv[2]), sys.argv[3]
KA = "-keepalive=false "   # experimento exploratorio: uma conexao TCP nova por requisicao
raw = f"/root/lab-ebpf/raw/{cfg}"; os.makedirs(raw, exist_ok=True)
rows = []
for kind, qps, conc in (("lat", 200, 8),):
    for r in range(1, reps+1):
        a_cp, a_w = cpustat(CP), cpustat(W1)
        t0 = time.time()
        js = sh(CP, f"kubectl -n bench exec cli -- fortio load -quiet {KA}-qps {qps} -c {conc} -t {dur} -json - http://srv:8080/echo")
        t1 = time.time()
        b_cp, b_w = cpustat(CP), cpustat(W1)
        open(f"{raw}/{kind}-{r}.json","w").write(js)
        d = json.loads(js); h = d["DurationHistogram"]; p = {x["Percentile"]: x["Value"]*1000 for x in h["Percentiles"]}
        codes = d.get("RetCodes", {}); ok = codes.get("200", 0); tot = h["Count"]
        row = dict(config=cfg, kind=kind, rep=r, qps_alvo=qps, conc=conc, qps_real=round(d["ActualQPS"],1),
                   media_ms=round(h["Avg"]*1000,3), p50_ms=round(p.get(50,0),3), p90_ms=round(p.get(90,0),3), p99_ms=round(p.get(99,0),3), p999_ms=round(p.get(99.9,0),3),
                   ok=ok, total=tot, erros=tot-ok, cpu_cp=round(busy(a_cp,b_cp),1), cpu_w1=round(busy(a_w,b_w),1),
                   mem_cp=memused(CP), mem_w1=memused(W1), inicio=round(t0,1), fim=round(t1,1),
                   steal_cp=round(steal(a_cp,b_cp),2), steal_w1=round(steal(a_w,b_w),2), host_load1=hostload())
        rows.append(row); print(json.dumps(row), flush=True)
        time.sleep(3)
json.dump(top_pods(), open(f"{raw}/top_pods.json","w"), indent=1)
json.dump(rows, open(f"{raw}/runs.json","w"), indent=1)
f = "/root/lab-ebpf/resultados-v2.csv"; novo = not os.path.exists(f)
with open(f, "a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); 
    if novo: w.writeheader()
    w.writerows(rows)
