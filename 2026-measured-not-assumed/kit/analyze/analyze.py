#!/usr/bin/env python3
"""Analysis of the k8s-tested campaign. Standard library only.

Reads data/raw/results/<scenario>/<condition>/repNN/ and writes:
  data/derived/runs.csv          one row per run with every derived metric
  paper/gen/numbers.tex          every number quoted in the paper, as \\R{key}
  paper/gen/*.tex, *.dat         tables and figure data
Usage: python3 scripts/analyze.py [results-dir]
"""
import csv, math, os, random, re, statistics as st, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data', 'raw', 'results')
GEN = os.path.join(ROOT, 'paper', 'gen')
DER = os.environ.get('K8S_TESTED_OUT', os.path.join(ROOT, 'data', 'derived'))   # where runs.csv is written
os.makedirs(DER, exist_ok=True)
TARGET = os.environ.get('K8S_TESTED_TARGET', 'node-w1')
STEAL_LIMIT = 20.0      # runs with control-plane VM steal >= this (percent) are flagged as contended
BOOT = 10000
SEED = 20261212

# ---------------------------------------------------------------- parsing
def events(d):
    ev = []
    for l in open(os.path.join(d, 'events.log')):
        p = l.split()
        if len(p) < 2: continue
        kv = dict(x.split('=', 1) for x in p[2:] if '=' in x)
        ev.append((float(p[0]), p[1], kv))
    return ev

def ev_t(ev, name):
    for t, n, kv in ev:
        if n == name: return t
    return None

def ev_kv(ev, name):
    for t, n, kv in ev:
        if n == name: return kv
    return {}

def probe(d, f='probe.csv'):
    rows = []
    p = os.path.join(d, f)
    if not os.path.exists(p): return rows
    with open(p) as fh:
        r = csv.reader(fh); next(r, None)
        for x in r:
            if len(x) < 5: continue
            rows.append((int(x[1]) / 1e9, int(x[3]) / 1e3, x[4], x[5] if len(x) > 5 else ''))
    rows.sort()
    return rows

def watch(d, name):
    p = os.path.join(d, name)
    out = []
    if not os.path.exists(p): return out
    for l in open(p):
        x = l.split()
        if len(x) >= 3: out.append((float(x[0]), x[1:]))
    return out

def cpu_fields(s):
    m = re.match(r'cpu\s+(.*)', s.strip())
    if not m: return None
    v = [float(a) for a in m.group(1).split()]
    return v

def host_info(d):
    """steal percent in the control-plane VM (and worker VM when it did not reboot) over the run, host load."""
    p = os.path.join(d, 'host.txt')
    res = {'steal_cp': None, 'steal_w1': None, 'load1': None, 'memavail_gb': None}
    if not os.path.exists(p): return res
    snaps = {}
    for l in open(p):
        tag = l.split()[0]
        cp = re.search(r'cp=\[(.*?)\]', l).group(1)
        w1 = re.search(r'w1=\[(.*?)\]', l).group(1)
        load = re.search(r'host_loadavg=([\d.]+)', l).group(1)
        mem = re.search(r'host_memavail_kb=(\d+)', l).group(1)
        snaps[tag] = (cp, w1, float(load), int(mem))
    if 'pre' in snaps and 'post' in snaps:
        res['load1'] = (snaps['pre'][2] + snaps['post'][2]) / 2
        res['memavail_gb'] = min(snaps['pre'][3], snaps['post'][3]) / 1048576
        for i, k in ((0, 'steal_cp'), (1, 'steal_w1')):
            a, b = snaps['pre'][i], snaps['post'][i]
            if not a or not b: continue
            fa, fb = cpu_fields(a.split(' ')[0] + ' ' + ' '.join(a.split()[1:11])), cpu_fields(b.split(' ')[0] + ' ' + ' '.join(b.split()[1:11]))
            ua, ub = float(a.split()[11]), float(b.split()[11])
            if fa is None or fb is None or ub < ua: continue   # rebooted in between
            dt = [y - x for x, y in zip(fa[:8], fb[:8])]
            tot = sum(dt)
            if tot > 0: res[k] = 100.0 * dt[7] / tot
    return res

# ---------------------------------------------------------------- per-scenario metrics
def errors_of(rows, t_from=None, t_to=None):
    return [r for r in rows if r[2] != '200' and (t_from is None or r[0] >= t_from) and (t_to is None or r[0] <= t_to)]

def classes(errs):
    c = defaultdict(int)
    for r in errs: c[r[2]] += 1
    return dict(c)

def pods_ready_curve(pw, target=None):
    """from the pod watch: list of (t, n_ready_not_deleting, n_ready_not_deleting_off_target)"""
    state = {}; curve = []
    for t, x in pw:
        if len(x) < 6: continue
        evn, name, node, phase, ready, dele = x[:6]
        if evn == 'DELETED': state.pop(name, None)
        else: state[name] = (node, ready == 'True' and dele == '<none>')
        n = sum(1 for v in state.values() if v[1])
        no = sum(1 for v in state.values() if v[1] and v[0] != target)
        curve.append((t, n, no))
    return curve

def eps_ready(ew):
    """from the EndpointSlice watch: list of (t, n_ready, n_ready_on_target, n_serving_terminating)"""
    out = []
    for t, x in ew:
        if len(x) < 7: continue
        addr, nodes, ready, serving, term = x[2], x[3], x[4], x[5], x[6]
        if addr == '<none>': out.append((t, 0, 0, 0)); continue
        nodes = nodes.split(','); ready = ready.split(','); serving = serving.split(','); term = term.split(',')
        nr = sum(1 for r in ready if r == 'true')
        nt = sum(1 for n, r in zip(nodes, ready) if r == 'true' and n == TARGET)
        nst = sum(1 for s, tm in zip(serving, term) if s == 'true' and tm == 'true')
        out.append((t, nr, nt, nst))
    return out

def first_after(seq, t0, pred):
    for item in seq:
        if item[0] >= t0 and pred(item): return item[0]
    return None

def run_common(d, ev, rows, t0):
    h = host_info(d)
    pre = [r for r in rows if r[0] < t0]
    lat_pre = sorted(r[1] for r in pre if r[2] == '200')
    return dict(steal_cp=h['steal_cp'], steal_w1=h['steal_w1'], load1=h['load1'], memavail_gb=h['memavail_gb'],
                pre_n=len(pre), pre_err=len(errors_of(pre)),
                pre_p50_ms=pct(lat_pre, 50), pre_p99_ms=pct(lat_pre, 99))

def pct(v, q):
    if not v: return None
    v = sorted(v); k = (len(v) - 1) * q / 100.0; f = math.floor(k); c = math.ceil(k)
    return v[int(k)] if f == c else v[f] + (v[c] - v[f]) * (k - f)

def node_failure(d):
    ev = events(d); rows = probe(d)
    t0 = ev_t(ev, 'fail_cmd_done'); ts = ev_t(ev, 'fail_cmd_start')
    if t0 is None: return None
    m = run_common(d, ev, rows, ts)
    nw = watch(d, 'watch-nodes.log'); pw = watch(d, 'watch-pods.log'); ew = watch(d, 'watch-eps.log')
    m['qmstop_s'] = t0 - ts
    m['notready_s'] = rel(first_after(nw, t0, lambda it: it[1][1] == TARGET and it[1][2] != 'True'), t0)
    m['noexec_taint_s'] = rel(first_after(nw, t0, lambda it: it[1][1] == TARGET and 'NoExecute' in it[1][4]), t0)
    er = eps_ready(ew)
    m['ep_removed_s'] = rel(first_after(er, t0, lambda it: it[2] == 0), t0)
    m['evict_s'] = rel(first_after(pw, t0, lambda it: len(it[1]) >= 6 and it[1][2] == TARGET and it[1][5] != '<none>'), t0)
    R = int(ev_kv(ev, 'placement').get('replicas', 4))
    curve = pods_ready_curve(pw, TARGET)
    m['restored_s'] = rel(first_after(curve, t0, lambda it: it[2] >= R), t0)
    m['on_target'] = int(ev_kv(ev, 'placement').get('on_target', -1))
    end = ev_t(ev, 'probe_stop')
    errs = errors_of(rows, ts)
    m['err_n'] = len(errs)
    m['req_n'] = len([r for r in rows if ts <= r[0] <= end])
    m['err_last_s'] = rel(max((r[0] for r in errs), default=None), t0)
    m['err_first_s'] = rel(min((r[0] for r in errs), default=None), t0)
    # error fraction while the dead pods were still listed as ready endpoints
    if m['ep_removed_s'] is not None:
        win = [r for r in rows if t0 <= r[0] < t0 + m['ep_removed_s'] - 1.0]
        m['err_frac_detect'] = len(errors_of(win)) / len(win) if win else None
    if m['ep_removed_s'] is not None:
        cut = t0 + m['ep_removed_s'] + 2.0
        m['err_detect_n'] = len([r for r in errs if r[0] <= cut])
        m['err_resid_n'] = len([r for r in errs if r[0] > cut])
    m['err_classes'] = classes(errs)
    m['recovered_ok'] = ev_t(ev, 'recovered') is not None
    return m

def rel(t, t0):
    return None if t is None or t0 is None else t - t0

def drain(d):
    ev = events(d); rows = probe(d); t0 = ev_t(ev, 'drain_start')
    if t0 is None: return None
    m = run_common(d, ev, rows, t0)
    m['drain_s'] = rel(ev_t(ev, 'drain_done'), t0)
    end = ev_t(ev, 'probe_stop')
    errs = errors_of(rows, t0)
    m['err_n'] = len(errs); m['req_n'] = len([r for r in rows if t0 <= r[0] <= end])
    m['err_classes'] = classes(errs)
    m['err_span_s'] = (max(r[0] for r in errs) - min(r[0] for r in errs)) if errs else 0.0
    er = [x for x in eps_ready(watch(d, 'watch-eps.log')) if x[0] >= t0]
    # time with zero ready endpoints
    zero = 0.0
    for (ta, na, _, _), (tb, _, _, _) in zip(er, er[1:] + [(end, 0, 0, 0)]):
        if na == 0: zero += max(0.0, min(tb, end) - ta)
    m['zero_ep_s'] = zero
    m['min_ready_ep'] = min((x[1] for x in er), default=None)
    curve = pods_ready_curve(watch(d, 'watch-pods.log'), TARGET)
    R = int(ev_kv(ev, 'placement').get('replicas', 4))
    m['restored_s'] = rel(first_after(curve, t0, lambda it: it[2] >= R), t0)
    m['on_target'] = int(ev_kv(ev, 'placement').get('on_target', -1))
    return m

def rollout(d):
    ev = events(d); rows = probe(d); t0 = ev_t(ev, 'rollout_start')
    if t0 is None: return None
    m = run_common(d, ev, rows, t0)
    m['rollout_s'] = rel(ev_t(ev, 'rollout_done'), t0)
    end = ev_t(ev, 'probe_stop')
    errs = errors_of(rows, t0)
    m['err_n'] = len(errs); m['req_n'] = len([r for r in rows if t0 <= r[0] <= end])
    m['err_classes'] = classes(errs)
    m['err_span_s'] = (max(r[0] for r in errs) - min(r[0] for r in errs)) if errs else 0.0
    return m

def parse_metrics_poll(d):
    out = []
    p = os.path.join(d, 'metrics-poll.log')
    if not os.path.exists(p): return out
    for l in open(p):
        x = l.split(' ', 1)
        if len(x) < 2: continue
        cpus = []
        for v in re.findall(r'"cpu":"(\d+)([nmu]?)"', x[1]):
            n, u = float(v[0]), v[1]
            cpus.append(n / 1e6 if u == 'n' else n / 1e3 if u == 'u' else n if u == 'm' else n * 1000)
        out.append((float(x[0]), cpus))
    return out

def hpa(d):
    ev = events(d); rows = probe(d, 'load.csv'); t0 = ev_t(ev, 'step_start')
    if t0 is None: return None
    m = run_common(d, ev, rows, t0)
    t1 = ev_t(ev, 'step_end')
    hw = watch(d, 'watch-hpa.log')     # t, [NAME CUR DES CPU LAST]
    def num(s):
        try: return float(s)
        except ValueError: return None
    hv = [(t, num(x[1]), num(x[2]), num(x[3])) for t, x in hw if len(x) >= 4]
    target_m = 100.0   # 50 % of the 200m request
    mp = parse_metrics_poll(d)
    base = next((it[1] for it in mp if it[0] >= t0), None)
    m['metric_api_above_s'] = rel(first_after(mp, t0, lambda it: it[1] != base and any(c > target_m for c in it[1])), t0)
    m['age_at_step_s'] = t0 - ev_t(ev, 'run_start')
    m['hpa_metric_above_s'] = rel(first_after(hv, t0, lambda it: it[3] is not None and it[3] > 50), t0)
    m['desired_up_s'] = rel(first_after(hv, t0, lambda it: it[2] is not None and it[2] > 1), t0)
    maxdes = max((x[2] for x in hv if x[0] >= t0 and x[0] <= t1 and x[2] is not None), default=None)
    m['max_desired'] = maxdes
    m['desired_max_s'] = rel(first_after(hv, t0, lambda it: it[2] == maxdes), t0) if maxdes else None
    tdu = t0 + m['desired_up_s'] if m['desired_up_s'] is not None else t1
    # time during which the HPA reported no CPU value, between the step start and the first scale-up decision
    none_s = 0.0; prev = None
    for t, cur, des, cpu in [x for x in hv]:
        if prev is not None:
            a, b = max(prev[0], t0), min(t, tdu)
            if b > a and prev[1] is None: none_s += b - a
        prev = (t, cpu)
    if prev is not None and prev[1] is None and tdu > max(prev[0], t0): none_s += tdu - max(prev[0], t0)
    m['hpa_nometric_s'] = none_s
    before = [x for x in hv if x[0] <= t0 + 1.0]
    m['des_at_step'] = before[-1][2] if before else None
    m['cpu_at_step'] = before[-1][3] if before else None
    pw_ = watch(d, 'watch-pods.log')
    m['unready_n'] = len([1 for t, x in pw_ if t0 <= t <= tdu and len(x) >= 5 and x[0] == 'MODIFIED' and x[4] == 'False'])
    last = {}; flaps = 0
    for t, x in pw_:
        if len(x) < 5: continue
        if last.get(x[1]) == 'True' and x[4] == 'False' and t0 <= t <= t1: flaps += 1
        last[x[1]] = x[4]
    m['unready_step_n'] = flaps
    curve = pods_ready_curve(pw_, None)
    m['ready_max_s'] = rel(first_after(curve, t0, lambda it: maxdes is not None and it[1] >= maxdes), t0)
    m['ready_2_s'] = rel(first_after(curve, t0, lambda it: it[1] >= 2), t0)
    step = [r for r in rows if t0 <= r[0] <= t1]
    m['req_n'] = len(step); errs = errors_of(step); m['err_n'] = len(errs); m['err_classes'] = classes(errs)
    m['slow_n'] = len([r for r in step if r[2] == '200' and r[1] > 1000])
    # 10-s bins; "settled" = start of first bin after which every bin has no error and p95 < 1 s
    bins = defaultdict(list)
    for r in step: bins[int((r[0] - t0) // 10)].append(r)
    keys = sorted(bins)
    settled = None
    for i, k in enumerate(keys):
        ok = all(not errors_of(bins[j]) and pct([r[1] for r in bins[j]], 95) < 1000 for j in keys[i:])
        if ok: settled = k * 10.0; break
    m['settled_s'] = settled
    last = [r[1] for r in step if r[0] >= t1 - 60 and r[2] == '200']
    m['final_p50_ms'] = pct(last, 50)
    return m

FUN = {'node-failure': node_failure, 'drain': drain, 'rollout': rollout, 'hpa-step': hpa}

# ---------------------------------------------------------------- statistics
def bootstrap_median_ci(v, rng, n=BOOT):
    if len(v) < 2: return (None, None)
    meds = sorted(st.median([rng.choice(v) for _ in v]) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n) - 1]

def bootstrap_diff_ci(a, b, rng, n=BOOT):
    if len(a) < 2 or len(b) < 2: return (None, None)
    ds = sorted(st.median([rng.choice(a) for _ in a]) - st.median([rng.choice(b) for _ in b]) for _ in range(n))
    return ds[int(0.025 * n)], ds[int(0.975 * n) - 1]

def mannwhitney(a, b):
    """two-sided Mann-Whitney U, normal approximation with tie and continuity correction; returns (U, p)"""
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0: return None, None
    allv = sorted([(x, 0) for x in a] + [(x, 1) for x in b])
    ranks = [0.0] * len(allv); i = 0; ties = 0.0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]: j += 1
        r = (i + j) / 2.0 + 1
        for k in range(i, j + 1): ranks[k] = r
        t = j - i + 1; ties += t ** 3 - t; i = j + 1
    r1 = sum(r for r, (x, g) in zip(ranks, allv) if g == 0)
    u1 = r1 - n1 * (n1 + 1) / 2.0; u = min(u1, n1 * n2 - u1)
    N = n1 + n2
    sd = math.sqrt(n1 * n2 / 12.0 * ((N + 1) - ties / (N * (N - 1))))
    if sd == 0: return u, 1.0
    z = (abs(u1 - n1 * n2 / 2.0) - 0.5) / sd
    p = math.erfc(max(z, 0) / math.sqrt(2))
    return u, min(1.0, p)

def cliffs_delta(a, b):
    if not a or not b: return None
    gt = sum(1 for x in a for y in b if x > y); lt = sum(1 for x in a for y in b if x < y)
    return (gt - lt) / (len(a) * len(b))

# ---------------------------------------------------------------- main
def main():
    runs = []
    for sc in sorted(os.listdir(RES)) if os.path.isdir(RES) else []:
        if sc not in FUN: continue
        for cond in sorted(os.listdir(os.path.join(RES, sc))):
            for rep in sorted(os.listdir(os.path.join(RES, sc, cond))):
                d = os.path.join(RES, sc, cond, rep)
                if not os.path.exists(os.path.join(d, 'events.log')): continue
                if 'run_end' not in open(os.path.join(d, 'events.log')).read(): continue
                m = FUN[sc](d)
                if m is None: continue
                m.update(scenario=sc, cond=cond, rep=int(rep[3:]))
                m['contended'] = m.get('steal_cp') is not None and m['steal_cp'] >= STEAL_LIMIT
                runs.append(m)
    keys = sorted({k for m in runs for k in m if k != 'err_classes'})
    with open(os.path.join(DER, 'runs.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(keys + ['err_classes'])
        for m in runs:
            w.writerow([fmtv(m.get(k)) for k in keys] + [';'.join(f'{a}:{b}' for a, b in sorted(m.get('err_classes', {}).items()))])
    print(f'{len(runs)} runs')
    return runs

def fmtv(v):
    if isinstance(v, float): return f'{v:.4f}'
    return '' if v is None else str(v)

def summary(runs):
    """plain-text medians per scenario and condition (used when report.py, the paper generator, is absent)"""
    keys = {'node-failure': ['notready_s', 'ep_removed_s', 'evict_s', 'restored_s', 'err_last_s', 'err_n'],
            'drain': ['err_n', 'zero_ep_s', 'drain_s'], 'rollout': ['err_n', 'rollout_s'],
            'hpa-step': ['hpa_metric_above_s', 'desired_up_s', 'ready_2_s', 'ready_max_s', 'settled_s', 'err_n']}
    g = defaultdict(list)
    for m in runs: g[(m['scenario'], m['cond'])].append(m)
    for (sc, c), rs in sorted(g.items()):
        parts = []
        for k in keys.get(sc, []):
            v = [m[k] for m in rs if m.get(k) is not None]
            if v: parts.append(f'{k}={st.median(v):.1f}')
        print(f'{sc:13s} {c:18s} n={len(rs):2d} ' + ' '.join(parts))

if __name__ == '__main__':
    R = main()
    try:
        import report
    except ImportError:
        summary(R)
    else:
        report.write(R)
