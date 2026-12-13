"""Writes paper/gen/numbers.tex, tables and figure data from the per-run metrics produced by analyze.py."""
import os, random, statistics as st, math
from collections import defaultdict
import analyze as A

GEN = A.GEN
os.makedirs(GEN, exist_ok=True)
NUM = {}

def put(k, v, nd=1):
    if v is None: NUM[k] = '--'; return
    if isinstance(v, str): NUM[k] = v; return
    if isinstance(v, bool): NUM[k] = str(v); return
    if isinstance(v, int) or (abs(v - round(v)) < 1e-9 and nd == 0): NUM[k] = f'{int(round(v))}'; return
    NUM[k] = f'{v:.{nd}f}'

def group(runs, sc, include_contended=True):
    g = defaultdict(list)
    for m in runs:
        if m['scenario'] == sc and (include_contended or not m['contended']): g[m['cond']].append(m)
    return g

def vals(rs, k):
    return [m[k] for m in rs if m.get(k) is not None]

def summ(prefix, v, rng, nd=1):
    put(prefix + '.n', len(v), 0)
    if not v: return
    v = sorted(v)
    counts = all(float(x).is_integer() for x in v)
    def pp(k, x):
        if counts and x is not None and float(x).is_integer(): put(k, int(round(x)), 0)
        else: put(k, x, nd)
    pp(prefix + '.med', st.median(v)); pp(prefix + '.min', v[0]); pp(prefix + '.max', v[-1])
    pp(prefix + '.q1', A.pct(v, 25)); pp(prefix + '.q3', A.pct(v, 75))
    put(prefix + '.mean', st.mean(v), nd)
    lo, hi = A.bootstrap_median_ci(v, rng); pp(prefix + '.lo', lo); pp(prefix + '.hi', hi)

def compare(prefix, a, b, rng, nd=1):
    if not a or not b: return
    lo, hi = A.bootstrap_diff_ci(a, b, rng)
    put(prefix + '.diff', st.median(a) - st.median(b), nd); put(prefix + '.difflo', lo, nd); put(prefix + '.diffhi', hi, nd)
    u, p = A.mannwhitney(a, b)
    if p is None: NUM[prefix + '.p'] = '--'
    elif p < 0.001: NUM[prefix + '.p'] = '<0.001'
    else: NUM[prefix + '.p'] = f'={p:.3f}'
    put(prefix + '.cliff', A.cliffs_delta(a, b), 2)
    if st.median(b): put(prefix + '.ratio', st.median(a) / st.median(b), 1)

def cell(rs, k, nd=1):
    v = sorted(vals(rs, k))
    if not v: return '--'
    f = f'{{:.{nd}f}}'
    return f'{f.format(st.median(v))} [{f.format(A.pct(v, 25))}, {f.format(A.pct(v, 75))}]'

def diag(rng):
    """Diagnostic node-failure runs (tol10) with sampling of kube-proxy NAT rules and conntrack on the
    control-plane VM, without and with deletion of the conntrack entries of the dead pods."""
    base = os.path.join(os.path.dirname(A.RES), 'results-diag', 'node-failure')
    if not os.path.isdir(base): return
    rows = []
    for c in ('diag-tol10', 'diag-tol10-flush'):
        p = os.path.join(base, c)
        if not os.path.isdir(p): continue
        res = []
        for rep in sorted(os.listdir(p)):
            d = os.path.join(p, rep)
            if 'run_end' not in open(os.path.join(d, 'events.log')).read(): continue
            m = A.node_failure(d)
            if m is None or m.get('ep_removed_s') is None: continue
            m['rep'] = rep
            ev = A.events(d); t0 = A.ev_t(ev, 'fail_cmd_done'); pr = A.probe(d)
            tep = t0 + m['ep_removed_s']
            m['resid_n'] = len(A.errors_of(pr, tep + 2.0))
            # conntrack samples after the worker endpoints left the NAT rules
            fresh, unrep, tgone = [], [], None
            lp = os.path.join(d, 'diag-cp.log')
            if os.path.exists(lp):
                for l in open(lp):
                    x = l.split(); t = float(x[0]); kv = dict(a.split('=', 1) for a in x[1:] if '=' in a)
                    if '10.42.1.' in kv.get('eps', '') or t < t0: continue
                    if tgone is None: tgone = t
                    if t < tgone + 1.0: continue
                    unrep.append(int(kv.get('ct_w1_unreplied', 0)))
                    if 'ct_w1_unreplied_fresh' in kv: fresh.append(int(kv['ct_w1_unreplied_fresh']))
            m['unrep_after'] = max(unrep) if unrep else None
            m['fresh_max'] = max(fresh) if fresh else None
            m['fresh_samples_pos'] = sum(1 for f in fresh if f > 0) if fresh else None
            res.append(m)
        if not res: continue
        key = 'flush' if c.endswith('flush') else 'noflush'
        put(f'diag.{key}.n', len(res), 0)
        summ(f'diag.{key}.resid_n', [m['resid_n'] for m in res], rng, 0)
        summ(f'diag.{key}.err_n', [m['err_n'] for m in res], rng, 0)
        summ(f'diag.{key}.ep_removed_s', [m['ep_removed_s'] for m in res], rng)
        res_last = [m['err_last_s'] - m['ep_removed_s'] for m in res if m.get('err_last_s') is not None]
        summ(f'diag.{key}.resid_span_s', res_last, rng)
        put(f'diag.{key}.zero_resid_runs', sum(1 for m in res if m['resid_n'] == 0), 0)
        u = [m['unrep_after'] for m in res if m['unrep_after'] is not None]
        summ(f'diag.{key}.unrep_after', u, rng, 0)
        fr = [m for m in res if m['fresh_max'] is not None]
        put(f'diag.{key}.fresh_runs', len(fr), 0)
        put(f'diag.{key}.fresh_pos_runs', sum(1 for m in fr if m['fresh_max'] > 0), 0)
        summ(f'diag.{key}.fresh_max', [m['fresh_max'] for m in fr], rng, 0)
        rows.append((c, res))
    if len(rows) == 2:
        compare('cmp.diag.resid_n', [m['resid_n'] for m in rows[0][1]], [m['resid_n'] for m in rows[1][1]], rng, 0)
    with open(os.path.join(A.DER, 'diag-runs.csv'), 'w') as f:
        f.write('cond,rep,ep_removed_s,err_n,resid_n,err_last_s,unrep_after,fresh_max\n')
        for c, res in rows:
            for m in res:
                f.write(f"{c},{m['rep'] if 'rep' in m else ''},{m['ep_removed_s']:.2f},{m['err_n']},{m['resid_n']},{A.fmtv(m.get('err_last_s'))},{A.fmtv(m.get('unrep_after'))},{A.fmtv(m.get('fresh_max'))}\n")

def write(runs):
    rng = random.Random(A.SEED)
    put('meta.runs', len(runs), 0)
    put('meta.steal_limit', A.STEAL_LIMIT, 0)
    put('meta.contended', sum(1 for m in runs if m['contended']), 0)
    put('meta.boot', A.BOOT, 0)
    st_cp = [m['steal_cp'] for m in runs if m.get('steal_cp') is not None]
    summ('meta.steal_cp', st_cp, rng); summ('meta.load1', vals(runs, 'load1'), rng)
    summ('meta.memavail', vals(runs, 'memavail_gb'), rng)
    put('meta.pre_err_total', sum(m.get('pre_err', 0) for m in runs), 0)
    put('meta.pre_req_total', sum(m.get('pre_n', 0) for m in runs), 0)
    summ('meta.pre_p50', vals(runs, 'pre_p50_ms'), rng, 1)
    summ('meta.pre_p99', vals(runs, 'pre_p99_ms'), rng, 1)

    # ---------------- node failure
    g = group(runs, 'node-failure')
    NFK = ['qmstop_s', 'notready_s', 'noexec_taint_s', 'ep_removed_s', 'evict_s', 'restored_s', 'err_n', 'err_detect_n', 'err_resid_n', 'err_last_s', 'err_frac_detect', 'req_n', 'steal_cp']
    for c, rs in g.items():
        for k in NFK:
            summ(f'nf.{c}.{k}', vals(rs, k), rng, 2 if k in ('err_frac_detect', 'qmstop_s') else 1)
        put(f'nf.{c}.recovered', sum(1 for m in rs if m['recovered_ok']), 0)
        put(f'nf.{c}.contended', sum(1 for m in rs if m['contended']), 0)
        # errors after the endpoint removal (residual window)
        res = [m['err_last_s'] - m['ep_removed_s'] for m in rs if m.get('err_last_s') is not None and m.get('ep_removed_s') is not None]
        summ(f'nf.{c}.residual_s', res, rng)
        put(f'nf.{c}.errfracpct.med', 100 * st.median(vals(rs, 'err_frac_detect')) if vals(rs, 'err_frac_detect') else None, 0)
    for a, b in (('default', 'tol10'), ('tol10', 'cm20-tol10'), ('default', 'cm20'), ('cm20', 'cm20-tol10'), ('default', 'cm20-tol10')):
        if a in g and b in g:
            for k in ('restored_s', 'err_n', 'err_detect_n', 'err_resid_n', 'err_last_s', 'notready_s'):
                compare(f'cmp.nf.{a}.{b}.{k}', vals(g[a], k), vals(g[b], k), rng)
    rows = []
    order = [c for c in ('default', 'tol10', 'cm20', 'cm20-tol10') if c in g]
    for c in order:
        rs = g[c]
        rows.append(f'\\texttt{{{c}}} & {len(rs)} & {cell(rs, "notready_s")} & {cell(rs, "ep_removed_s")} & {cell(rs, "evict_s")} & {cell(rs, "restored_s")} & {cell(rs, "err_last_s")} & {cell(rs, "err_n", 0)} \\\\')
    open(os.path.join(GEN, 'tab_nf.tex'), 'w').write('\n'.join(rows) + '\n')
    # box plot data (prepared): restored_s and err_last_s
    with open(os.path.join(GEN, 'fig_nf_box.tex'), 'w') as f:
        for i, c in enumerate(order):
            for k, col in (('restored_s', 'black'), ('err_last_s', 'red!70!black')):
                v = sorted(vals(g[c], k))
                if not v: continue
                x = i + (0.18 if k == 'err_last_s' else -0.18); w = 0.13
                q1, md, q3 = A.pct(v, 25), st.median(v), A.pct(v, 75)
                f.write(f'\\draw[{col}] (axis cs:{x:.2f},{v[0]:.2f}) -- (axis cs:{x:.2f},{q1:.2f}) (axis cs:{x:.2f},{q3:.2f}) -- (axis cs:{x:.2f},{v[-1]:.2f});\n')
                f.write(f'\\draw[{col}] (axis cs:{x-w/2:.2f},{v[0]:.2f}) -- (axis cs:{x+w/2:.2f},{v[0]:.2f}) (axis cs:{x-w/2:.2f},{v[-1]:.2f}) -- (axis cs:{x+w/2:.2f},{v[-1]:.2f});\n')
                f.write(f'\\draw[{col}, fill=white] (axis cs:{x-w:.2f},{q1:.2f}) rectangle (axis cs:{x+w:.2f},{q3:.2f});\n')
                f.write(f'\\draw[{col}, very thick] (axis cs:{x-w:.2f},{md:.2f}) -- (axis cs:{x+w:.2f},{md:.2f});\n')
    # timelines of the run with the median restored_s per condition
    for c in order:
        rs = sorted([m for m in g[c] if m.get('restored_s') is not None], key=lambda m: m['restored_s'])
        if not rs: continue
        m = rs[len(rs) // 2]
        d = os.path.join(A.RES, 'node-failure', c, f'rep{m["rep"]:02d}')
        ev = A.events(d); t0 = A.ev_t(ev, 'fail_cmd_done'); rows_ = A.probe(d)
        b = defaultdict(lambda: [0, 0])
        for r in rows_:
            s = math.floor(r[0] - t0)
            b[s][0] += 1; b[s][1] += (r[2] != '200')
        with open(os.path.join(GEN, f'fig_tl_{c}.dat'), 'w') as f:
            f.write('t n err pct\n')
            for s in sorted(b):
                if -10 <= s <= (m['restored_s'] + 15):
                    f.write(f'{s} {b[s][0]} {b[s][1]} {100.0 * b[s][1] / b[s][0]:.1f}\n')
        for k in ('notready_s', 'ep_removed_s', 'evict_s', 'restored_s', 'err_last_s'):
            put(f'tl.{c}.{k}', m.get(k), 1)
        put(f'tl.{c}.rep', m['rep'], 0); put(f'tl.{c}.err_n', m['err_n'], 0)
        with open(os.path.join(GEN, f'fig_tl_marks_{c}.tex'), 'w') as f:
            for k, col, lab, side in (('notready_s', 'blue', 'not ready', 'right'), ('evict_s', 'orange!80!black', 'evicted', 'left'), ('restored_s', 'green!50!black', 'restored', 'right')):
                v = m.get(k)
                if v is None or (k == 'evict_s' and m.get('restored_s') is not None and m['restored_s'] - v < 20): lab = ''
                if v is None: continue
                pos = 0.85
                if k == 'restored_s': pos = 0.6; side = 'left' if v > 300 else 'right'
                f.write(f'\\draw[{col}, {"thick" if k == "restored_s" else "dashed"}] (axis cs:{v:.1f},0) -- (axis cs:{v:.1f},100) node[pos={pos}, {side}, font=\\tiny]{{{lab}}};\n')

    # ---------------- drain and rollout
    for sc, short, ks in (('drain', 'dr', ['err_n', 'zero_ep_s', 'drain_s', 'restored_s', 'err_span_s', 'steal_cp', 'req_n']),
                          ('rollout', 'ro', ['err_n', 'rollout_s', 'err_span_s', 'steal_cp', 'req_n'])):
        g = group(runs, sc)
        for c, rs in g.items():
            for k in ks: summ(f'{short}.{c}.{k}', vals(rs, k), rng)
            put(f'{short}.{c}.zero_runs', sum(1 for m in rs if m['err_n'] == 0), 0)
            put(f'{short}.{c}.contended', sum(1 for m in rs if m['contended']), 0)
            cls = defaultdict(int)
            for m in rs:
                for a_, b_ in m['err_classes'].items(): cls[a_] += b_
            for a_, b_ in cls.items(): put(f'{short}.{c}.cls.{a_}', b_, 0)
            put(f'{short}.{c}.err_total', sum(m['err_n'] for m in rs), 0)
            put(f'{short}.{c}.req_total', sum(m['req_n'] for m in rs), 0)
            tot = sum(m['req_n'] for m in rs)
            if tot: put(f'{short}.{c}.err_pct', 100.0 * sum(m['err_n'] for m in rs) / tot, 1)
        conds = sorted(g)
        for a in conds:
            for b in conds:
                if a < b: compare(f'cmp.{short}.{a}.{b}.err_n', vals(g[a], 'err_n'), vals(g[b], 'err_n'), rng)
        order = [c for c in (['nopdb', 'pdb', 'nopdb-graceful', 'pdb-graceful'] if sc == 'drain' else ['noprobe', 'probe', 'probe-graceful']) if c in g]
        rows = []
        for c in order:
            rs = g[c]
            cls = defaultdict(int)
            for m in rs:
                for a_, b_ in m['err_classes'].items(): cls[a_] += b_
            clss = ', '.join(f'{k} {v}' for k, v in sorted(cls.items(), key=lambda x: -x[1])) or 'none'
            extra = f'{cell(rs, "zero_ep_s")} & {cell(rs, "drain_s")}' if sc == 'drain' else f'{cell(rs, "rollout_s")}'
            tail = '' if sc == 'drain' else f' & {clss}'
            rows.append(f'\\texttt{{{c}}} & {len(rs)} & {cell(rs, "err_n", 0)} & {sum(1 for m in rs if m["err_n"] == 0)} & {extra}{tail} \\\\')
        open(os.path.join(GEN, f'tab_{short}.tex'), 'w').write('\n'.join(rows) + '\n')
        with open(os.path.join(GEN, f'fig_{short}_strip.dat'), 'w') as f:
            f.write('x y\n')
            for i, c in enumerate(order):
                for j, m in enumerate(sorted(g[c], key=lambda m: m['rep'])):
                    f.write(f'{i + (j - 4.5) * 0.03:.3f} {m["err_n"] + 1}\n')

    # ---------------- HPA
    g = group(runs, 'hpa-step')
    HK = ['age_at_step_s', 'hpa_nometric_s', 'unready_n', 'unready_step_n', 'des_at_step', 'cpu_at_step', 'metric_api_above_s', 'hpa_metric_above_s', 'desired_up_s', 'desired_max_s', 'ready_2_s', 'ready_max_s', 'settled_s', 'err_n', 'slow_n', 'req_n', 'max_desired', 'final_p50_ms', 'steal_cp']
    for c, rs in g.items():
        for k in HK: summ(f'hpa.{c}.{k}', vals(rs, k), rng)
        put(f'hpa.{c}.contended', sum(1 for m in rs if m['contended']), 0)
        # decomposition: metric lag (desired_up), actuation (ready_2 - desired_up)
        act = [m['ready_2_s'] - m['desired_up_s'] for m in rs if m.get('ready_2_s') is not None and m.get('desired_up_s') is not None]
        summ(f'hpa.{c}.actuation_s', act, rng)
    for a, b in (('tcp-ms60', 'tcp-ms15'), ('ms60', 'ms15'), ('ms15', 'tcp-ms15'), ('ms60', 'tcp-ms60')):
        if a in g and b in g:
            for k in ('desired_up_s', 'ready_2_s', 'ready_max_s', 'settled_s', 'err_n', 'slow_n'):
                compare(f'cmp.hpa.{a}.{b}.{k}', vals(g[a], k), vals(g[b], k), rng)
    rows = []
    for c in [c for c in ('tcp-ms15', 'tcp-ms60', 'ms15', 'ms60') if c in g]:
        rs = g[c]
        put(f'hpa.{c}.prescaled', sum(1 for m in rs if (m.get('des_at_step') or 0) > 1), 0)
        put(f'hpa.{c}.reached6', sum(1 for m in rs if m.get('ready_max_s') is not None and (m.get('max_desired') or 0) >= 6), 0)
        put(f'hpa.{c}.reachedmax', sum(1 for m in rs if m.get('ready_max_s') is not None), 0)
        put(f'hpa.{c}.nometric_runs', sum(1 for m in rs if (m.get('hpa_nometric_s') or 0) > 0), 0)
        if not c.startswith('tcp-'): continue
        rows.append(f'\\texttt{{{c}}} & {len(rs)} & {cell(rs, "metric_api_above_s")} & {cell(rs, "desired_up_s")} & {cell(rs, "ready_2_s")} & {cell(rs, "ready_max_s")} & {cell(rs, "err_n", 0)} & {cell(rs, "final_p50_ms", 0)} \\\\')
    open(os.path.join(GEN, 'tab_hpa.tex'), 'w').write('\n'.join(rows) + '\n')
    for c in g:
        rs = sorted([m for m in g[c] if m.get('desired_up_s') is not None], key=lambda m: m['desired_up_s'])
        if not rs: continue
        m = rs[len(rs) // 2]
        d = os.path.join(A.RES, 'hpa-step', c, f'rep{m["rep"]:02d}')
        ev = A.events(d); t0 = A.ev_t(ev, 'step_start'); rows_ = A.probe(d, 'load.csv')
        b = defaultdict(list)
        for r in rows_: b[int((r[0] - t0) // 10)].append(r)
        curve = A.pods_ready_curve(A.watch(d, 'watch-pods.log'), None)
        def ready_at(t):
            n = 0
            for tt, nn, _ in curve:
                if tt <= t: n = nn
            return n
        with open(os.path.join(GEN, f'fig_hpa_{c}.dat'), 'w') as f:
            f.write('t p95 err ready\n')
            for k in sorted(b):
                p95 = A.pct([r[1] for r in b[k] if r[2] == '200'], 95)
                errp = 100.0 * len(A.errors_of(b[k])) / len(b[k])
                f.write(f'{k * 10 + 5} {(p95 or 0) / 1000:.3f} {errp:.1f} {ready_at(t0 + k * 10 + 10)}\n')
        put(f'tlh.{c}.rep', m['rep'], 0)

    diag(rng)
    with open(os.path.join(GEN, 'numbers.tex'), 'w') as f:
        f.write('% generated by scripts/analyze.py -- do not edit by hand\n')
        for k in sorted(NUM):
            f.write(f'\\expandafter\\def\\csname res@{k}\\endcsname{{{NUM[k]}}}\n')
    print(f'{len(NUM)} numbers written')
